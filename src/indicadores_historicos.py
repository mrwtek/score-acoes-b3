"""
Indicadores trimestrais derivados das demonstracoes da CVM.

O `cvm.py` traz conta bruta; aqui ela vira ROE, margem e alavancagem, um
ponto por trimestre. A separacao e de proposito: numero de balanco nao muda,
convencao de indicador muda -- e quando mudar, basta recalcular isto, sem
rebaixar nada.

TRES CONVENCOES, escritas porque cada uma tem alternativa defensavel:

1. **Fluxo em 12 meses moveis, nao no trimestre anualizado.** Receita e lucro
   de um trimestre multiplicados por 4 carregam a sazonalidade inteira para a
   nota: a Petrobras concentra impairment no 4T, e varejo concentra venda.
   Somar os quatro ultimos trimestres tira isso sem suavizar de verdade.
   O custo e precisar de 4 trimestres antes do primeiro ponto.

2. **Saldo de balanco do trimestre final, nao a media do periodo.** PL medio
   e mais correto em teoria para ROE; na pratica, com republicacao e cisao no
   meio do caminho, a media esconde de onde veio o numero. Fica o saldo, que
   e conferivel linha a linha contra o arquivo da CVM.

3. **Margem sobre receita do mesmo periodo de 12 meses.** Misturar lucro de
   12 meses com receita de um trimestre daria margem de ~400%.

O que NAO esta aqui: P/L e P/VP. Os dois dependem de preco, que muda todo
dia, e misturar as duas frequencias numa tabela trimestral confundiria. Quem
quiser multiplos cruza com `cotacoes_historicas` na hora da analise.
"""

import sqlite3

import numpy as np
import pandas as pd

import setores
from paths import CAMINHO_BANCO

# Trimestres somados para formar o periodo de 12 meses.
TRIMESTRES_NO_ANO = 4

# Conta de fluxo (soma ao longo do periodo) e conta de saldo (valor na data).
# Somar saldo daria patrimonio liquido quadruplicado -- o tipo de erro que
# passa porque o numero continua parecendo dinheiro.
CONTAS_DE_FLUXO = ("receita", "resultado_bruto", "ebit", "lucro_liquido")
CONTAS_DE_SALDO = ("ativo_total", "patrimonio_liquido",
                   "divida_curto_prazo", "divida_longo_prazo")


def carregar_trimestres(ticker=None):
    """Tabela `fundamentos_trimestrais` como DataFrame, ordenada no tempo."""
    conexao = sqlite3.connect(CAMINHO_BANCO)
    if ticker:
        df = pd.read_sql_query(
            "SELECT * FROM fundamentos_trimestrais WHERE ticker = ? "
            "ORDER BY ticker, data_fim",
            conexao, params=(str(ticker).strip().upper(),),
        )
    else:
        df = pd.read_sql_query(
            "SELECT * FROM fundamentos_trimestrais ORDER BY ticker, data_fim",
            conexao,
        )
    conexao.close()
    return df


def serie_indicadores(ticker=None, minimo_trimestres=TRIMESTRES_NO_ANO):
    """Um ponto por trimestre, com os indicadores de 12 meses moveis.

    Devolve DataFrame vazio quando nao ha trimestre suficiente. Os primeiros
    tres trimestres de cada ticker saem sem indicador de fluxo, de proposito:
    ainda nao existe um ano para somar, e inventar um ano com tres trimestres
    seria pior que nao responder.
    """
    df = carregar_trimestres(ticker)
    if df.empty:
        return df

    partes = []
    for nome_ticker, bloco in df.groupby("ticker"):
        bloco = bloco.sort_values("data_fim").copy()

        # A serie mistura dois tamanhos de periodo: trimestre (3 meses, do
        # ITR) e ano cheio (12 meses, do DFP, nos anos sem ITR -- caso de
        # BBAS3 e BBDC4 antes de 2022). Somar quatro linhas anuais daria
        # quatro anos chamados de um, entao cada tamanho e tratado por si.
        for coluna in CONTAS_DE_FLUXO:
            if coluna not in bloco:
                continue
            doze_meses = pd.Series(index=bloco.index, dtype=float)

            trimestrais = bloco["periodo_meses"] == 3
            if trimestrais.any():
                doze_meses.loc[trimestrais] = (
                    bloco.loc[trimestrais, coluna]
                    .rolling(TRIMESTRES_NO_ANO, min_periods=minimo_trimestres)
                    .sum()
                )

            anuais = bloco["periodo_meses"] == 12
            if anuais.any():
                # ja e um ano; nao ha o que somar
                doze_meses.loc[anuais] = bloco.loc[anuais, coluna]

            bloco[f"{coluna}_12m"] = doze_meses

        bloco["divida_bruta"] = (
            bloco.get("divida_curto_prazo", pd.Series(dtype=float)).fillna(0)
            + bloco.get("divida_longo_prazo", pd.Series(dtype=float)).fillna(0)
        )
        # soma de dois ausentes e ausencia, nao zero
        sem_divida = (bloco.get("divida_curto_prazo").isna()
                      & bloco.get("divida_longo_prazo").isna())
        bloco.loc[sem_divida, "divida_bruta"] = None

        bloco["roe"] = _razao(bloco.get("lucro_liquido_12m"),
                              bloco.get("patrimonio_liquido")) * 100
        bloco["roa"] = _razao(bloco.get("lucro_liquido_12m"),
                              bloco.get("ativo_total")) * 100
        bloco["margem_liquida"] = _razao(bloco.get("lucro_liquido_12m"),
                                         bloco.get("receita_12m")) * 100
        bloco["margem_bruta"] = _razao(bloco.get("resultado_bruto_12m"),
                                       bloco.get("receita_12m")) * 100
        bloco["margem_ebit"] = _razao(bloco.get("ebit_12m"),
                                      bloco.get("receita_12m")) * 100
        bloco["divida_patrimonio"] = _razao(bloco.get("divida_bruta"),
                                            bloco.get("patrimonio_liquido"))

        # Indicador que o setor nao usa vira ausente, pela mesma regra do
        # score (setores.py): banco nao tem ROA comparavel nem divida/PL que
        # queira dizer alavancagem indevida.
        for indicador in setores.indicadores_nao_aplicaveis(nome_ticker):
            if indicador in bloco.columns:
                bloco[indicador] = None

        partes.append(bloco)

    return pd.concat(partes, ignore_index=True)


def _razao(numerador, denominador):
    """Divisao que devolve ausente em vez de inf quando o denominador zera.

    O ausente e `np.nan` e nao `pd.NA` de proposito: NAType nao converte para
    float, e matplotlib e seaborn quebram com ele na hora de desenhar. Quem
    produz dado para grafico entrega NaN.
    """
    if numerador is None or denominador is None:
        return pd.Series(dtype=float)
    denominador = denominador.astype(float).replace(0, np.nan)
    return numerador.astype(float) / denominador


def variacao_anual(serie_de_indicadores, coluna, trimestres=TRIMESTRES_NO_ANO):
    """Variacao do indicador contra o mesmo trimestre do ano anterior.

    Comparar trimestre com o anterior mistura sazonalidade com tendencia;
    comparar com o mesmo trimestre de um ano atras e o que o mercado faz.
    """
    return serie_de_indicadores.groupby("ticker")[coluna].pct_change(trimestres)


def _imprimir_serie(ticker):
    serie = serie_indicadores(ticker)
    if serie.empty:
        print(f"{ticker}: nenhum trimestre no banco. Rode backfill_cvm.py.")
        return

    colunas = ["data_fim", "tipo", "receita_12m", "lucro_liquido_12m",
               "roe", "margem_liquida", "divida_patrimonio"]
    visivel = serie[[c for c in colunas if c in serie.columns]].copy()
    for coluna in ("receita_12m", "lucro_liquido_12m"):
        if coluna in visivel:
            visivel[coluna] = (visivel[coluna] / 1e9).round(2)

    print(f"\n{ticker} -- indicadores de 12 meses moveis (R$ bi, % )")
    print(visivel.to_string(index=False))


if __name__ == "__main__":
    import sys

    alvos = sys.argv[1:] or ["PETR4"]
    for alvo in alvos:
        _imprimir_serie(alvo.upper())
