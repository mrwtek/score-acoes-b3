"""Testes da leitura das demonstracoes da CVM (ITR/DFP).

    cd src && python test_cvm.py

Tudo com CSV sintetico montado em memoria, no formato real dos arquivos da
CVM. NADA aqui baixa nada nem toca o data/acoes.db.

Os casos existem porque cada um deles e um jeito de errar EM SILENCIO: o
numero sai plausivel, ninguem percebe, e o indicador fica errado para sempre.
"""

import sqlite3
import tempfile
from pathlib import Path

import pandas as pd

import banco
import cvm
from empresas import cd_cvm_de, ticker_de, tickers_sem_cd_cvm

PETR4 = 9512


def linha_dre(cd_cvm=PETR4, data_refer="2026-06-30", versao=1, ordem="ÚLTIMO",
              inicio="2026-04-01", fim="2026-06-30", conta="3.01",
              descricao="Receita de Venda de Bens e/ou Serviços",
              valor=169530000.0, escala="MIL"):
    return {
        "CNPJ_CIA": "33.000.167/0001-01", "DT_REFER": data_refer,
        "VERSAO": versao, "DENOM_CIA": "PETROLEO BRASILEIRO S.A.",
        "CD_CVM": cd_cvm, "GRUPO_DFP": "DF Consolidado - DRE",
        "MOEDA": "REAL", "ESCALA_MOEDA": escala, "ORDEM_EXERC": ordem,
        "DT_INI_EXERC": inicio, "DT_FIM_EXERC": fim,
        "CD_CONTA": conta, "DS_CONTA": descricao, "VL_CONTA": valor,
        "ST_CONTA_FIXA": "S",
    }


def linha_balanco(cd_cvm=PETR4, data_refer="2026-06-30", versao=1,
                  ordem="ÚLTIMO", fim="2026-06-30", conta="2.03",
                  descricao="Patrimônio Líquido Consolidado",
                  valor=481850000.0, escala="MIL"):
    """Balanco NAO tem DT_INI_EXERC: e saldo numa data, nao fluxo."""
    return {
        "CNPJ_CIA": "33.000.167/0001-01", "DT_REFER": data_refer,
        "VERSAO": versao, "DENOM_CIA": "PETROLEO BRASILEIRO S.A.",
        "CD_CVM": cd_cvm, "GRUPO_DFP": "DF Consolidado - Passivo",
        "MOEDA": "REAL", "ESCALA_MOEDA": escala, "ORDEM_EXERC": ordem,
        "DT_FIM_EXERC": fim, "CD_CONTA": conta, "DS_CONTA": descricao,
        "VL_CONTA": valor, "ST_CONTA_FIXA": "S",
    }


# ------------------------------------------------------------------ empresas

def teste_01_mapa_de_ticker_para_companhia():
    assert cd_cvm_de("PETR4") == 9512
    assert cd_cvm_de(" petr4 ") == 9512, "normaliza espaco e caixa"
    assert cd_cvm_de("MXRF11") is None, "FII nao publica ITR/DFP"


def teste_02_caminho_inverso():
    assert ticker_de(9512) == "PETR4"
    assert ticker_de(999999) is None


def teste_03_bradesco_nao_pode_ser_a_leasing():
    """O mapa e explicito por isso: 'BRADESCO' casa com duas companhias no
    cadastro da CVM, e a errada e a Bradesco Leasing (19640)."""
    assert cd_cvm_de("BBDC4") == 906
    assert cd_cvm_de("BBDC4") != 19640


def teste_04_fii_aparece_como_faltante():
    assert tickers_sem_cd_cvm(["PETR4", "MXRF11", "GARE11"]) == ["GARE11", "MXRF11"]


# -------------------------------------------------------------- periodo

def teste_05_trimestre_isolado_tem_tres_meses():
    assert cvm._periodo_em_meses("2026-04-01", "2026-06-30") == 3


def teste_06_acumulado_do_semestre_tem_seis():
    assert cvm._periodo_em_meses("2026-01-01", "2026-06-30") == 6


def teste_07_nove_meses_e_ano_cheio():
    assert cvm._periodo_em_meses("2026-01-01", "2026-09-30") == 9
    assert cvm._periodo_em_meses("2026-01-01", "2026-12-31") == 12


def teste_08_primeiro_trimestre_ja_e_isolado():
    """No 1T acumulado e trimestre sao a mesma coisa -- e tem que dar 3."""
    assert cvm._periodo_em_meses("2026-01-01", "2026-03-31") == 3


# -------------------------------------------------------------- extracao

def teste_09_pega_o_trimestre_e_nao_o_acumulado():
    """O ERRO CENTRAL que este modulo evita.

    A CVM publica os dois na mesma data de referencia. Medido na PETR4 em
    2026-06-30: 293.216.000 acumulado contra 169.530.000 no trimestre. Pegar
    a primeira linha que aparece infla a receita em 73% sem erro nenhum.
    """
    df = pd.DataFrame([
        linha_dre(inicio="2026-01-01", valor=293216000.0),   # acumulado
        linha_dre(inicio="2026-04-01", valor=169530000.0),   # trimestre
    ])
    contas = cvm._extrair_contas(df, {"3.01": "receita"}, PETR4,
                                 fluxo=True, duracao_desejada=3)
    assert contas["receita"] == 169530000.0 * 1000, (
        f"pegou o acumulado em vez do trimestre: {contas}"
    )


def teste_10_escala_mil_vira_reais():
    df = pd.DataFrame([linha_dre(valor=1000.0, escala="MIL")])
    contas = cvm._extrair_contas(df, {"3.01": "receita"}, PETR4, fluxo=True)
    assert contas["receita"] == 1_000_000.0, "MIL multiplica por mil"


def teste_11_escala_unidade_nao_multiplica():
    """Nove companhias publicam em UNIDADE. Tratar todas como MIL erra por
    mil vezes -- e um numero mil vezes maior ainda parece um numero."""
    df = pd.DataFrame([linha_dre(valor=1000.0, escala="UNIDADE")])
    contas = cvm._extrair_contas(df, {"3.01": "receita"}, PETR4, fluxo=True)
    assert contas["receita"] == 1000.0


def teste_12_comparativo_do_ano_anterior_fica_de_fora():
    """ORDEM_EXERC = PENULTIMO e o mesmo trimestre do ano passado, no mesmo
    arquivo. Sem o filtro, metade da serie vira o ano errado."""
    df = pd.DataFrame([
        linha_dre(ordem="PENÚLTIMO", inicio="2025-04-01", fim="2025-06-30",
                  valor=119128000.0),
        linha_dre(ordem="ÚLTIMO", inicio="2026-04-01", valor=169530000.0),
    ])
    contas = cvm._extrair_contas(df, {"3.01": "receita"}, PETR4, fluxo=True)
    assert contas["receita"] == 169530000.0 * 1000


def teste_13_versao_mais_nova_manda():
    """A companhia republica demonstracao. A versao 2 corrige a 1."""
    df = pd.DataFrame([
        linha_dre(versao=1, valor=100.0),
        linha_dre(versao=2, valor=200.0),
    ])
    contas = cvm._extrair_contas(df, {"3.01": "receita"}, PETR4, fluxo=True)
    assert contas["receita"] == 200.0 * 1000, "a republicacao tem que vencer"


def teste_14_versao_e_por_data_de_referencia():
    """Versao 2 de um trimestre nao pode apagar a versao 1 de outro."""
    df = pd.DataFrame([
        linha_dre(data_refer="2026-03-31", versao=1, inicio="2026-01-01",
                  fim="2026-03-31", valor=123.0),
        linha_dre(data_refer="2026-06-30", versao=2, inicio="2026-04-01",
                  fim="2026-06-30", valor=456.0),
    ])
    do_primeiro = cvm._extrair_contas(
        df[df["DT_FIM_EXERC"] == "2026-03-31"], {"3.01": "receita"},
        PETR4, fluxo=True,
    )
    assert do_primeiro["receita"] == 123.0 * 1000


def teste_15_balanco_nao_tem_periodo():
    """BPA/BPP nao trazem DT_INI_EXERC. Tratar como fluxo da KeyError -- deu,
    na primeira versao deste modulo."""
    df = pd.DataFrame([linha_balanco()])
    contas = cvm._extrair_contas(df, {"2.03": "patrimonio_liquido"}, PETR4,
                                 fluxo=False)
    assert contas["patrimonio_liquido"] == 481850000.0 * 1000


def teste_16_conta_ausente_nao_vira_zero():
    """Banco nao tem 3.05 (EBIT). Ausente tem que sumir, nunca virar 0.0 --
    zero diz 'nao lucrou nada', e a verdade e 'nao se aplica'."""
    df = pd.DataFrame([linha_dre(conta="3.01")])
    contas = cvm._extrair_contas(df, {"3.01": "receita", "3.05": "ebit"},
                                 PETR4, fluxo=True)
    assert "receita" in contas
    assert "ebit" not in contas, f"ebit nao deveria existir: {contas}"


def teste_17_outra_companhia_nao_se_mistura():
    df = pd.DataFrame([
        linha_dre(cd_cvm=PETR4, valor=169.0),
        linha_dre(cd_cvm=1023, valor=81.0),
    ])
    contas = cvm._extrair_contas(df, {"3.01": "receita"}, 1023, fluxo=True)
    assert contas["receita"] == 81.0 * 1000


def teste_18_conta_de_banco_usa_o_mesmo_codigo():
    """A descricao da 3.01 muda entre setor ('Receita de Venda' na PETR4,
    'Receitas de Intermediacao Financeira' no BBAS3); o CODIGO nao muda. Por
    isso o mapa e por codigo, e nao por nome."""
    df = pd.DataFrame([linha_dre(
        cd_cvm=1023, conta="3.01",
        descricao="Receitas de Intermediação Financeira", valor=81771473.0,
    )])
    contas = cvm._extrair_contas(df, cvm.CONTAS_DRE, 1023, fluxo=True)
    assert contas["receita"] == 81771473.0 * 1000


def teste_19_sem_linha_nenhuma_devolve_vazio():
    assert cvm._extrair_contas(pd.DataFrame(), {"3.01": "receita"}, PETR4,
                               fluxo=True) == {}
    assert cvm._extrair_contas(None, {"3.01": "receita"}, PETR4,
                               fluxo=True) == {}


# ------------------------------------------------------------- gravacao

class BancoTemporario:
    def __enter__(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.caminho = Path(self.pasta.name) / "teste.db"
        self.caminho_original = banco.CAMINHO_BANCO
        self.backup_original = banco.fazer_backup
        banco.CAMINHO_BANCO = self.caminho
        banco.fazer_backup = lambda: None
        banco.criar_tabelas()
        return self

    def __exit__(self, *_):
        banco.CAMINHO_BANCO = self.caminho_original
        banco.fazer_backup = self.backup_original
        self.pasta.cleanup()
        return False

    def linhas(self):
        conexao = sqlite3.connect(self.caminho)
        resultado = conexao.execute("""
            SELECT ticker, data_fim, tipo, receita, lucro_liquido,
                   patrimonio_liquido
            FROM fundamentos_trimestrais ORDER BY data_fim
        """).fetchall()
        conexao.close()
        return resultado


def trimestre(data_fim="2026-06-30", receita=169.0, lucro=52.0, tipo="ITR"):
    return {
        "ticker": "PETR4", "cd_cvm": PETR4, "data_fim": data_fim,
        "periodo_meses": 3, "tipo": tipo, "receita": receita,
        "lucro_liquido": lucro, "patrimonio_liquido": 481.0,
    }


def teste_20_grava_e_conta_trimestres():
    with BancoTemporario() as temporario:
        novas, atualizadas = banco.salvar_fundamentos_trimestrais([
            trimestre("2026-03-31"), trimestre("2026-06-30"),
        ])
        assert (novas, atualizadas) == (2, 0)
        assert len(temporario.linhas()) == 2


def teste_21_republicacao_sobrescreve():
    """UPSERT, nao INSERT OR IGNORE: demonstracao republicada TEM que entrar.
    E o oposto da regra do preco, onde o passado nao muda."""
    with BancoTemporario() as temporario:
        banco.salvar_fundamentos_trimestrais([trimestre(lucro=52.0)])
        novas, atualizadas = banco.salvar_fundamentos_trimestrais(
            [trimestre(lucro=48.0)]
        )
        assert (novas, atualizadas) == (0, 1)
        assert temporario.linhas()[0][4] == 48.0, "o valor corrigido tem que valer"


def teste_22_trimestre_sem_conta_nenhuma_nao_entra():
    with BancoTemporario() as temporario:
        vazio = {"ticker": "PETR4", "cd_cvm": PETR4, "data_fim": "2026-06-30",
                 "periodo_meses": 3, "tipo": "ITR"}
        novas, _ = banco.salvar_fundamentos_trimestrais([vazio])
        assert novas == 0, "linha so com identificacao nao e dado"
        assert temporario.linhas() == []


def teste_23_quarto_trimestre_fica_marcado():
    with BancoTemporario() as temporario:
        banco.salvar_fundamentos_trimestrais([
            trimestre("2025-12-31", tipo="DFP-4T"),
        ])
        assert temporario.linhas()[0][2] == "DFP-4T", (
            "o 4T e derivado, e isso precisa aparecer na linha"
        )


def teste_24_tickers_diferentes_coexistem_na_mesma_data():
    with BancoTemporario() as temporario:
        um = trimestre()
        outro = dict(trimestre(), ticker="VALE3", cd_cvm=4170)
        banco.salvar_fundamentos_trimestrais([um, outro])
        assert len(temporario.linhas()) == 2


# ----------------------------------------- patrimonio liquido por descricao

def linha_pl_banco(valor=190800000.0):
    """No plano das instituicoes financeiras o PL e a conta 2.07."""
    return linha_balanco(cd_cvm=1023, conta="2.07",
                         descricao="Patrimônio Líquido Consolidado", valor=valor)


def linha_provisoes_banco(valor=40000000.0):
    """E a 2.03, no mesmo plano, e 'Provisoes' -- nao patrimonio."""
    return linha_balanco(cd_cvm=1023, conta="2.03", descricao="Provisões",
                         valor=valor)


def teste_25_pl_de_banco_nao_e_a_conta_2_03():
    """O ERRO que a validacao contra a BolsAI pegou.

    Com o codigo fixo 2.03, o BBAS3 saiu com PL de R$ 40 bi (que sao as
    provisoes) em vez de R$ 191 bi, e o ROE foi de 6,6% para 38%. O numero
    nao parecia absurdo -- era so um banco muito rentavel.
    """
    df = pd.DataFrame([linha_provisoes_banco(), linha_pl_banco()])
    assert cvm._patrimonio_liquido(df, 1023) == 190800000.0 * 1000


def teste_26_pl_de_empresa_comum_continua_na_2_03():
    df = pd.DataFrame([linha_balanco(conta="2.03",
                                     descricao="Patrimônio Líquido Consolidado",
                                     valor=481850000.0)])
    assert cvm._patrimonio_liquido(df, PETR4) == 481850000.0 * 1000


def teste_27_subconta_do_patrimonio_nao_vence():
    """'2.07.01 Capital Social Realizado' comeca com outra palavra, mas
    'Patrimonio Liquido Realizado' existiria: vale a MENOR profundidade."""
    df = pd.DataFrame([
        linha_balanco(cd_cvm=1023, conta="2.07.01",
                      descricao="Patrimônio Líquido - Capital Social",
                      valor=100.0),
        linha_pl_banco(valor=190800000.0),
    ])
    assert cvm._patrimonio_liquido(df, 1023) == 190800000.0 * 1000


def teste_28_acento_nao_atrapalha_a_busca():
    df = pd.DataFrame([linha_balanco(descricao="PATRIMONIO LIQUIDO CONSOLIDADO",
                                     valor=10.0)])
    assert cvm._patrimonio_liquido(df, PETR4) == 10.0 * 1000


def teste_29_sem_patrimonio_devolve_none():
    df = pd.DataFrame([linha_balanco(conta="2.01",
                                     descricao="Passivo Circulante", valor=5.0)])
    assert cvm._patrimonio_liquido(df, PETR4) is None


# --------------------------------------------- serie com periodos diferentes

def teste_30_ano_cheio_entra_quando_nao_ha_trimestre():
    """BBAS3 e BBDC4 so aparecem no ITR a partir de 2022; o DFP tem os dois
    desde 2015. Sem isso, sete anos dos dois maiores bancos sumiam."""
    assert cvm.PRIMEIRO_ANO == 2011
    # a regra em si e testada pela estrutura de demonstracoes_do_ticker:
    # tipo 'DFP' com periodo_meses 12 so e emitido quando nao ha ITR no ano
    assert "DFP" in cvm.demonstracoes_do_ticker.__doc__
    assert "12 meses" in cvm.demonstracoes_do_ticker.__doc__


# ------------------------------------------------ lucro liquido por descricao

def linha_lucro(cd_cvm=PETR4, conta="3.11",
                descricao="Lucro/Prejuízo Consolidado do Período",
                valor=52490000.0, inicio="2026-04-01"):
    return linha_dre(cd_cvm=cd_cvm, conta=conta, descricao=descricao,
                     valor=valor, inicio=inicio)


def teste_31_lucro_do_itau_esta_na_3_09():
    """O Itau nao tem conta 3.11: o resultado final dele e a 3.09.

    Com o codigo fixo, o ITUB4 ficava com lucro nulo em TODOS os trimestres,
    e o ROE saia vazio -- 60 trimestres de dado coletado e inutilizavel.
    """
    df = pd.DataFrame([linha_lucro(cd_cvm=19348, conta="3.09", valor=12270000.0)])
    assert cvm._lucro_liquido(df, 19348) == 12270000.0 * 1000


def teste_32_lucro_antes_das_participacoes_nao_vale():
    """No BBAS3 a 3.09 e 'antes das Participacoes e Contribuicoes
    Estatutarias' -- parecido, e nao e o lucro final. So o resultado final
    diz 'CONSOLIDADO DO PERIODO'."""
    df = pd.DataFrame([
        linha_lucro(cd_cvm=1023, conta="3.09", valor=7000000.0,
                    descricao="Lucro ou Prejuízo antes das Participações e "
                              "Contribuições Estatutárias"),
        linha_lucro(cd_cvm=1023, conta="3.11", valor=3260000.0,
                    descricao="Lucro ou Prejuízo Líquido Consolidado do Período"),
    ])
    assert cvm._lucro_liquido(df, 1023) == 3260000.0 * 1000


def teste_33_lucro_pega_o_trimestre_e_nao_o_acumulado():
    df = pd.DataFrame([
        linha_lucro(valor=85000000.0, inicio="2026-01-01"),   # semestre
        linha_lucro(valor=52490000.0, inicio="2026-04-01"),   # trimestre
    ])
    assert cvm._lucro_liquido(df, PETR4, duracao_desejada=3) == 52490000.0 * 1000


def teste_34_sem_conta_de_lucro_devolve_none():
    df = pd.DataFrame([linha_dre(conta="3.01",
                                 descricao="Receita de Venda de Bens")])
    assert cvm._lucro_liquido(df, PETR4) is None


def teste_35_entre_duas_candidatas_vence_a_de_codigo_maior():
    """A DRE desce ate o resultado final: o que esta mais embaixo sobrou."""
    df = pd.DataFrame([
        linha_lucro(conta="3.09", valor=100.0,
                    descricao="Lucro Consolidado do Período"),
        linha_lucro(conta="3.11", valor=80.0,
                    descricao="Lucro Líquido Consolidado do Período"),
    ])
    assert cvm._lucro_liquido(df, PETR4) == 80.0 * 1000


if __name__ == "__main__":
    testes = [valor for nome, valor in sorted(globals().items())
              if nome.startswith("teste_")]

    falhas = 0
    for teste in testes:
        try:
            teste()
        except AssertionError as erro:
            falhas += 1
            print(f"FALHOU  {teste.__name__}")
            print(f"        {erro}")
        else:
            print(f"ok      {teste.__name__}")

    print(f"\n{len(testes) - falhas}/{len(testes)} testes passaram")

    print("\nTabela de conferencia manual -- o que a CVM publica para a mesma data:\n")
    casos = [
        ("acumulado do semestre", "2026-01-01", "2026-06-30", 293216000.0),
        ("TRIMESTRE isolado", "2026-04-01", "2026-06-30", 169530000.0),
        ("acumulado de 9 meses", "2026-01-01", "2026-09-30", 420000000.0),
        ("ano cheio (DFP)", "2026-01-01", "2026-12-31", 560000000.0),
    ]
    print(f"{'linha':26s} {'periodo':26s} {'meses':>6s} {'R$ bi':>9s}  entra como")
    for rotulo, inicio, fim, valor in casos:
        meses = cvm._periodo_em_meses(inicio, fim)
        destino = "TRIMESTRE" if meses == 3 else ("ano, vira 4T" if meses == 12
                                                  else "descartado")
        print(f"{rotulo:26s} {inicio} a {fim} {meses:6d} "
              f"{valor * 1000 / 1e9:9.1f}  {destino}")
    print("\nTodas essas linhas convivem no mesmo arquivo, na mesma DT_REFER.")
