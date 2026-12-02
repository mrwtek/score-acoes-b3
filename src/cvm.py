"""
Demonstracoes financeiras historicas da CVM (ITR e DFP).

POR QUE EXISTE. A BolsAI entrega o indicador do ULTIMO balanco e mais nada: no
banco ha 90 registros de fundamento e todos descrevem o mesmo trimestre -- o
P/L muda porque o preco muda, o ROE so se mexeu uma vez em dois meses. Sem
serie de fundamento nao da para perguntar se margem caindo antecipa preco
caindo, nem para medir CAGR sobre numero proprio.

A brapi entrega 63 trimestres prontos, mas so para PETR4, VALE3 e ITUB4 neste
plano -- os outros respondem HTTP 403 nos modulos financeiros. O Yahoo entrega
5 trimestres e nada de FII. A CVM entrega tudo, de graca, sem cota e sem
token: e a fonte primaria de onde as outras tiram.

ESTRUTURA DOS ARQUIVOS, que nao e obvia e ja confundiu na primeira leitura:

- ITR = trimestral, DFP = anual. Um ZIP por ano, varios CSV dentro
  (DRE, BPA, BPP, DFC, DMPL...), em `;` e latin-1.
- `_con` e consolidado, `_ind` e individual. Usamos o consolidado: e o que
  inclui as controladas, e e sobre ele que o mercado fala.
- **A DRE do ITR traz DOIS periodos para a mesma data**: o acumulado do
  exercicio (01/01 a 30/06) e o TRIMESTRE ISOLADO (01/04 a 30/06). Medido na
  PETR4 em 2026-06-30: 293.216.000 acumulado contra 169.530.000 no trimestre.
  Pegar a linha errada infla a receita em 73% sem nenhum erro aparecer. Por
  isso `_periodo_em_meses()` existe e por isso ele e testado.
- **O balanco (BPA/BPP) nao tem DT_INI_EXERC**: e saldo numa data, nao fluxo
  de um periodo. Tratar igual a DRE da KeyError -- e deu, na primeira versao.
- `ORDEM_EXERC` separa o periodo atual ('ULTIMO') do comparativo do ano
  anterior ('PENULTIMO'), que vem no mesmo arquivo.
- `VERSAO` existe porque a companhia republica. Vale a maior versao de cada
  (companhia, data de referencia).
- `ESCALA_MOEDA` e 'MIL' para quase todo mundo e 'UNIDADE' para alguns. Ignorar
  isso erra por mil vezes -- aqui tudo e normalizado para reais.

O 4o trimestre nao existe no ITR: a companhia entrega o DFP anual no lugar.
Ele e derivado em `trimestre_do_quarto()`: ano cheio menos os nove meses
acumulados do ITR do 3T.

Uso:
    from cvm import baixar_ano, demonstracoes_do_ticker
"""

import io
import json
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

from empresas import cd_cvm_de
from paths import CAMINHO_BANCO

# Os ZIPs ficam em cache no disco: sao dezenas de MB por ano. Fora do git
# (data/ ja esta ignorado so para *.db, entao a pasta entra no .gitignore
# por nome).
PASTA_CACHE = CAMINHO_BANCO.parent / "cvm_cache"

# O CACHE NAO E ETERNO, e achar isso custou uma temporada de balanco inteira.
# O conjunto da CVM e republicado: o ano corrente ganha as entregas novas da
# temporada, e o ano FECHADO tambem volta a mudar. Medido em 02/12/2026, com
# o cache baixado em 12/11: o itr_2026 estava sem o 3T de BBAS3, FIQE3, ITSA4
# e PETR4, e o backfill dava "0 novos" sem reclamar de nada; e o itr_2024, que
# ja deveria estar morto, tinha trocado de tamanho (32.725.967 -> 32.726.012
# bytes), com Last-Modified de 29/11/2026.
# Por isso cada ZIP guarda aqui o ETag e o tamanho que tinha quando desceu, e
# um HEAD antes de reusar diz se ainda serve.
CAMINHO_META_CACHE = PASTA_CACHE / "_cache_cvm.json"

URL_ITR = ("https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/"
           "itr_cia_aberta_{ano}.zip")
URL_DFP = ("https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/"
           "dfp_cia_aberta_{ano}.zip")

# Dados abertos, sem token. O User-Agent e generico de proposito: nao
# identifica a maquina nem o usuario.
CABECALHO = {"User-Agent": "analise-b3/1.0 (uso local, dados abertos)"}

TIMEOUT_SEGUNDOS = 120

# O conjunto da CVM comeca em 2011 no formato atual.
PRIMEIRO_ANO = 2011

ENCODING_CVM = "latin-1"
SEPARADOR_CVM = ";"

# Contas que interessam, por CD_CONTA. O codigo e estavel entre empresas; a
# DESCRICAO nao e -- a 3.01 e "Receita de Venda de Bens e/ou Servicos" na
# PETR4 e "Receitas de Intermediacao Financeira" no BBAS3. Casar por descricao
# quebraria em banco, que e metade desta carteira.
CONTAS_DRE = {
    "3.01": "receita",
    "3.03": "resultado_bruto",
    "3.05": "ebit",            # so existe em nao-financeira
}
CONTAS_BPA = {
    "1": "ativo_total",
}
# Divida so existe assim em empresa nao-financeira. Em banco o passivo e
# captacao, nao divida, e o setores.py ja diz que divida/PL nao se aplica a
# financeira -- entao aqui o campo fica ausente, que e a verdade.
CONTAS_BPP = {
    "2.01.04": "divida_curto_prazo",
    "2.02.01": "divida_longo_prazo",
}

# O PATRIMONIO LIQUIDO NAO TEM CODIGO FIXO, e isso custou caro na primeira
# versao. Em empresa nao-financeira ele e a conta 2.03; em instituicao
# financeira, 2.03 e "Provisoes" e o PL e a 2.07.
# Medido no BBAS3 em 2026-06-30: 2.03 = R$ 40 bi (provisoes), 2.07 = R$ 191 bi
# (patrimonio). Usar o codigo fixo dava ROE de 38% onde a BolsAI dizia 6,6%,
# porque o lucro estava sendo dividido pelas provisoes.
# Por isso esta conta e achada pela DESCRICAO, que e estavel entre os dois
# planos, e nao pelo codigo, que nao e.
DESCRICAO_PATRIMONIO = "PATRIMONIO LIQUIDO"

# O LUCRO LIQUIDO TAMBEM NAO TEM CODIGO FIXO, pelo mesmo motivo e com a mesma
# consequencia. Medido em 2026:
#   PETR4, BBAS3 -> 3.11 "Lucro/Prejuizo Consolidado do Periodo"
#   ITUB4        -> 3.09 "Lucro/Prejuizo Consolidado do Periodo" (e nao tem 3.11)
# No BBAS3 a 3.09 existe e e OUTRA coisa ("antes das Participacoes e
# Contribuicoes Estatutarias"), entao casar por codigo erra dos dois lados:
# o Itau ficava sem lucro nenhum (ROE nulo) e o BB pegaria o lucro antes das
# participacoes. A descricao distingue: so o resultado final diz
# "CONSOLIDADO DO PERIODO".
DESCRICAO_LUCRO = "LUCRO"
TRECHO_LUCRO_FINAL = "CONSOLIDADO DO PERIODO"

ESCALAS = {"MIL": 1000.0, "UNIDADE": 1.0}

# Um "trimestre" raramente fecha em 90 dias redondos (o exercicio social varia).
# A faixa separa trimestre isolado (3 meses) de acumulado (6, 9 ou 12) com
# folga, sem deixar nada no meio.
DIAS_MINIMOS_TRIMESTRE = 80
DIAS_MAXIMOS_TRIMESTRE = 100


def _caminho_cache(tipo, ano):
    return PASTA_CACHE / f"{tipo.lower()}_cia_aberta_{ano}.zip"


def _ler_meta_cache():
    """Metadados dos ZIPs ja baixados. Ausente ou ilegivel vira {}.

    Meta quebrada nao pode derrubar o backfill: sem ela a conferencia cai na
    comparacao por tamanho, que e mais fraca mas funciona.
    """
    if not CAMINHO_META_CACHE.exists():
        return {}
    try:
        return json.loads(CAMINHO_META_CACHE.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}


def _gravar_meta_cache(chave, dados):
    meta = _ler_meta_cache()
    meta[chave] = dados
    try:
        PASTA_CACHE.mkdir(parents=True, exist_ok=True)
        CAMINHO_META_CACHE.write_text(
            json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    except OSError as erro:
        print(f"AVISO: nao consegui gravar {CAMINHO_META_CACHE.name}: {erro}")


def _cache_esta_atual(tipo, ano, destino):
    """O ZIP em disco ainda bate com o do servidor?

    Decide por HEAD, que nao baixa corpo. If-Modified-Since NAO serve aqui:
    medido em 02/12/2026, o servidor da CVM devolve 200 mesmo quando a data
    enviada e posterior ao Last-Modified dele -- ou seja, ignora o cabecalho.

    Sem rede, ou sem resposta util, devolve True de proposito: dado velho
    atrapalha menos que backfill que nao roda.
    """
    chave = f"{tipo.lower()}_{ano}"
    url = (URL_ITR if tipo == "ITR" else URL_DFP).format(ano=ano)

    try:
        resposta = requests.head(url, headers=CABECALHO,
                                 timeout=TIMEOUT_SEGUNDOS)
    except requests.RequestException as erro:
        print(f"AVISO: nao consegui conferir {tipo} {ano} no servidor "
              f"({erro.__class__.__name__}). Usando o cache como esta.")
        return True

    if resposta.status_code != 200:
        print(f"AVISO: HEAD de {tipo} {ano} devolveu HTTP "
              f"{resposta.status_code}. Usando o cache como esta.")
        return True

    etag_servidor = resposta.headers.get("ETag")
    gravado = _ler_meta_cache().get(chave) or {}

    if etag_servidor and gravado.get("etag"):
        return etag_servidor == gravado["etag"]

    # Sem ETag gravado -- o caso de todo ZIP que desceu antes desta mudanca.
    # Comparar o tamanho evita rebaixar centenas de MB so para criar a meta.
    tamanho_servidor = resposta.headers.get("Content-Length")
    if tamanho_servidor is None:
        return True
    try:
        tamanho_local = destino.stat().st_size
        igual = int(tamanho_servidor) == tamanho_local
    except (ValueError, OSError):
        return True

    if igual:
        _gravar_meta_cache(chave, {
            "etag": etag_servidor,
            "last_modified": resposta.headers.get("Last-Modified"),
            "tamanho": tamanho_local,
        })
    return igual


def baixar_ano(tipo, ano, forcar=False):
    """Baixa (ou reusa do cache) o ZIP de um ano. Devolve o caminho, ou None.

    `tipo` e 'ITR' ou 'DFP'. O cache nao e eterno: antes de reusar um ZIP, um
    HEAD confere se o do servidor continua o mesmo, porque a CVM republica
    (ver CAMINHO_META_CACHE). `forcar=True` rebaixa sem conferir.
    """
    tipo = tipo.upper()
    if tipo not in ("ITR", "DFP"):
        raise ValueError(f"tipo invalido: {tipo!r}. Use 'ITR' ou 'DFP'.")

    destino = _caminho_cache(tipo, ano)
    if destino.exists() and not forcar:
        if _cache_esta_atual(tipo, ano, destino):
            return destino
        print(f"{tipo} {ano}: mudou no servidor desde o download, rebaixando.")

    url = (URL_ITR if tipo == "ITR" else URL_DFP).format(ano=ano)
    try:
        resposta = requests.get(url, headers=CABECALHO, timeout=TIMEOUT_SEGUNDOS)
    except requests.RequestException as erro:
        print(f"ERRO de rede ao baixar {tipo} {ano}: "
              f"{erro.__class__.__name__}: {erro}")
        # com copia em disco, o que ja temos vale mais que nada
        return destino if destino.exists() else None

    if resposta.status_code == 404:
        # ano ainda nao publicado, ou anterior ao inicio do conjunto
        return None
    if resposta.status_code != 200:
        print(f"ERRO HTTP {resposta.status_code} ao baixar {tipo} {ano}.")
        return destino if destino.exists() else None

    PASTA_CACHE.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(resposta.content)
    _gravar_meta_cache(f"{tipo.lower()}_{ano}", {
        "etag": resposta.headers.get("ETag"),
        "last_modified": resposta.headers.get("Last-Modified"),
        "tamanho": len(resposta.content),
    })
    return destino


def _ler_csv_do_zip(caminho_zip, sufixo):
    """Le um CSV de dentro do ZIP pelo sufixo do nome ('DRE_con', 'BPA_con')."""
    with zipfile.ZipFile(caminho_zip) as arquivo:
        nomes = [n for n in arquivo.namelist() if sufixo.lower() in n.lower()]
        if not nomes:
            return None
        bruto = arquivo.read(nomes[0])
    return pd.read_csv(io.BytesIO(bruto), sep=SEPARADOR_CVM,
                       encoding=ENCODING_CVM, low_memory=False)


def _apenas_ultima_versao(df):
    """A companhia republica; vale a maior VERSAO de cada (CD_CVM, DT_REFER)."""
    if df is None or df.empty:
        return df
    chaves = ["CD_CVM", "DT_REFER"]
    maiores = df.groupby(chaves)["VERSAO"].transform("max")
    return df[df["VERSAO"] == maiores]


def _apenas_exercicio_atual(df):
    """Fora o comparativo do ano anterior, que vem no mesmo arquivo.

    O valor chega acentuado ('ULTIMO' com acento) e o acento ja apareceu
    diferente dependendo de como o CSV foi lido, entao a comparacao e pelo
    comeco da palavra, sem acento e sem depender de encoding.
    """
    if df is None or df.empty:
        return df
    ordem = df["ORDEM_EXERC"].astype(str).str.upper()
    return df[ordem.str.startswith(("ÚLTIMO", "ULTIMO", "�LTIMO"))]


def _periodo_em_meses(inicio, fim):
    """Duracao aproximada em meses, para separar trimestre de acumulado."""
    if pd.isna(inicio) or pd.isna(fim):
        return None
    dias = (pd.to_datetime(fim) - pd.to_datetime(inicio)).days + 1
    return round(dias / 30.44)


def _em_reais(valor, escala):
    """VL_CONTA vem em milhares para quase todo mundo. Normaliza para reais."""
    if pd.isna(valor):
        return None
    return float(valor) * ESCALAS.get(str(escala).strip().upper(), 1.0)


def _sem_acento(texto):
    """Descricao comparavel, sem depender de acento nem de caixa."""
    import unicodedata

    normalizado = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in normalizado if not unicodedata.combining(c)).upper()


def _patrimonio_liquido(df, cd_cvm):
    """Acha o PL pela descricao, porque o codigo muda de plano para plano.

    Entre as contas que comecam com 'PATRIMONIO LIQUIDO', vale a de menor
    profundidade: 2.07 e o patrimonio, 2.07.01 e so o capital social.
    """
    if df is None or df.empty:
        return None

    df = _apenas_ultima_versao(_apenas_exercicio_atual(df[df["CD_CVM"] == cd_cvm]))
    if df.empty:
        return None

    descricoes = df["DS_CONTA"].map(_sem_acento)
    candidatas = df[descricoes.str.startswith(DESCRICAO_PATRIMONIO)]
    if candidatas.empty:
        return None

    profundidade = candidatas["CD_CONTA"].astype(str).str.count(r"\.")
    linha = candidatas.loc[profundidade.idxmin()]
    return _em_reais(linha["VL_CONTA"], linha["ESCALA_MOEDA"])


def _lucro_liquido(df, cd_cvm, duracao_desejada=3):
    """Acha o lucro final pela descricao, nao pelo codigo (3.09 ou 3.11).

    Havendo mais de uma candidata, vale a de MAIOR codigo: a DRE desce ate o
    resultado final, entao o que esta mais embaixo e o que sobrou.
    """
    if df is None or df.empty:
        return None

    df = _apenas_ultima_versao(_apenas_exercicio_atual(df[df["CD_CVM"] == cd_cvm]))
    if df.empty:
        return None

    duracoes = df.apply(
        lambda linha: _periodo_em_meses(linha["DT_INI_EXERC"],
                                        linha["DT_FIM_EXERC"]),
        axis=1,
    )
    df = df[duracoes == duracao_desejada]
    if df.empty:
        return None

    descricoes = df["DS_CONTA"].map(_sem_acento)
    candidatas = df[descricoes.str.startswith(DESCRICAO_LUCRO)
                    & descricoes.str.contains(TRECHO_LUCRO_FINAL)]
    if candidatas.empty:
        return None

    linha = candidatas.sort_values("CD_CONTA").iloc[-1]
    return _em_reais(linha["VL_CONTA"], linha["ESCALA_MOEDA"])


def _extrair_contas(df, mapa_contas, cd_cvm, fluxo, duracao_desejada=3):
    """Devolve {nome_da_conta: valor_em_reais} para uma companhia.

    `fluxo=True` para DRE (tem periodo e precisa escolher a duracao certa);
    `fluxo=False` para balanco, que e saldo numa data e nem tem DT_INI_EXERC.
    """
    if df is None or df.empty:
        return {}

    df = df[df["CD_CVM"] == cd_cvm]
    df = _apenas_ultima_versao(_apenas_exercicio_atual(df))
    if df.empty:
        return {}

    if fluxo:
        duracoes = df.apply(
            lambda linha: _periodo_em_meses(linha["DT_INI_EXERC"],
                                            linha["DT_FIM_EXERC"]),
            axis=1,
        )
        df = df[duracoes == duracao_desejada]
        if df.empty:
            return {}

    resultado = {}
    for codigo, nome in mapa_contas.items():
        linhas = df[df["CD_CONTA"].astype(str).str.strip() == codigo]
        if linhas.empty:
            continue
        linha = linhas.iloc[0]
        resultado[nome] = _em_reais(linha["VL_CONTA"], linha["ESCALA_MOEDA"])
    return resultado


def trimestres_do_ano(ticker, ano, tipo="ITR"):
    """Lista de dicionarios, um por trimestre fechado do ano, para o ticker.

    Cada item tem data_fim, periodo_meses, tipo e as contas achadas. Trimestre
    sem demonstracao simplesmente nao aparece -- ausencia nao vira zero.
    """
    cd_cvm = cd_cvm_de(ticker)
    if cd_cvm is None:
        return []

    caminho = baixar_ano(tipo, ano)
    if caminho is None:
        return []

    dre = _ler_csv_do_zip(caminho, "DRE_con")
    bpa = _ler_csv_do_zip(caminho, "BPA_con")
    bpp = _ler_csv_do_zip(caminho, "BPP_con")
    if dre is None:
        return []

    duracao = 3 if tipo.upper() == "ITR" else 12
    da_empresa = _apenas_ultima_versao(
        _apenas_exercicio_atual(dre[dre["CD_CVM"] == cd_cvm])
    )
    if da_empresa.empty:
        return []

    saida = []
    for data_fim in sorted(da_empresa["DT_FIM_EXERC"].dropna().unique()):
        recorte_dre = dre[dre["DT_FIM_EXERC"] == data_fim]
        contas = _extrair_contas(recorte_dre, CONTAS_DRE, cd_cvm,
                                 fluxo=True, duracao_desejada=duracao)
        lucro = _lucro_liquido(recorte_dre, cd_cvm, duracao)
        if lucro is not None:
            contas["lucro_liquido"] = lucro
        if not contas:
            continue

        for tabela, mapa in ((bpa, CONTAS_BPA), (bpp, CONTAS_BPP)):
            if tabela is None:
                continue
            recorte = tabela[tabela["DT_FIM_EXERC"] == data_fim]
            contas.update(_extrair_contas(recorte, mapa, cd_cvm, fluxo=False))

        if bpp is not None:
            patrimonio = _patrimonio_liquido(
                bpp[bpp["DT_FIM_EXERC"] == data_fim], cd_cvm
            )
            if patrimonio is not None:
                contas["patrimonio_liquido"] = patrimonio

        contas.update({
            "ticker": str(ticker).strip().upper(),
            "cd_cvm": cd_cvm,
            "data_fim": str(data_fim),
            "periodo_meses": duracao,
            "tipo": tipo.upper(),
        })
        saida.append(contas)
    return saida


def acumulado_de_nove_meses(ticker, ano):
    """Contas de fluxo acumuladas de 01/01 ate 30/09, do ITR do 3o trimestre.

    So serve para derivar o 4o trimestre, que nao existe no ITR.
    """
    cd_cvm = cd_cvm_de(ticker)
    caminho = baixar_ano("ITR", ano)
    if cd_cvm is None or caminho is None:
        return {}

    dre = _ler_csv_do_zip(caminho, "DRE_con")
    if dre is None:
        return {}

    contas = _extrair_contas(dre, CONTAS_DRE, cd_cvm, fluxo=True,
                             duracao_desejada=9)
    lucro = _lucro_liquido(dre, cd_cvm, duracao_desejada=9)
    if lucro is not None:
        contas["lucro_liquido"] = lucro
    return contas


def trimestre_do_quarto(ticker, ano):
    """O 4o trimestre, derivado: ano cheio (DFP) menos os nove meses do ITR.

    Devolve None quando falta uma das duas pontas. Derivar com uma ponta so
    daria um numero plausivel e errado -- que e o pior tipo de numero.
    """
    anuais = trimestres_do_ano(ticker, ano, tipo="DFP")
    if not anuais:
        return None

    anual = max(anuais, key=lambda item: item["data_fim"])
    nove_meses = acumulado_de_nove_meses(ticker, ano)
    if not nove_meses:
        return None

    quarto = dict(anual)
    quarto["periodo_meses"] = 3
    quarto["tipo"] = "DFP-4T"
    for nome in list(CONTAS_DRE.values()) + ["lucro_liquido"]:
        if nome in anual and nome in nove_meses:
            quarto[nome] = anual[nome] - nove_meses[nome]
        else:
            # conta que existe no ano mas nao nos nove meses viraria o ano
            # inteiro disfarcado de trimestre
            quarto.pop(nome, None)
    return quarto


def demonstracoes_do_ticker(ticker, primeiro_ano=PRIMEIRO_ANO, ultimo_ano=None):
    """Periodos fechados do ticker, do mais antigo ao mais novo.

    Em geral sao trimestres (ITR, 3 meses) mais o quarto derivado do anual.
    Quando um ano nao tem ITR nenhum, entra o ANO CHEIO (DFP, 12 meses) com
    `periodo_meses` 12, em vez de o ano sumir.

    Isso nao e detalhe: BBAS3 e BBDC4 so aparecem no conjunto ITR a partir de
    2022, enquanto o DFP tem os dois desde pelo menos 2015. Descartar o anual
    custava sete anos de serie dos dois maiores bancos da carteira -- e sem
    aviso nenhum, porque a tabela simplesmente comecava depois.

    Quem consome precisa olhar `periodo_meses`: somar quatro linhas de 12
    meses daria quatro anos empilhados chamados de um ano.
    """
    ultimo_ano = ultimo_ano or datetime.now().year
    tudo = []
    for ano in range(primeiro_ano, ultimo_ano + 1):
        trimestres = trimestres_do_ano(ticker, ano, tipo="ITR")
        tudo.extend(trimestres)

        quarto = trimestre_do_quarto(ticker, ano)
        if quarto is not None:
            tudo.append(quarto)
        elif not trimestres:
            # sem ITR no ano, o anual e tudo o que existe
            tudo.extend(trimestres_do_ano(ticker, ano, tipo="DFP"))

    # O 4T derivado e o anual terminam na mesma data (31/12). O derivado
    # vence: 3 meses dizem mais que 12, e o anual ja entrou nos outros anos.
    prioridade = {"ITR": 0, "DFP-4T": 1, "DFP": 2}
    por_data = {}
    for item in sorted(tudo, key=lambda i: prioridade.get(i["tipo"], 9),
                       reverse=True):
        por_data[item["data_fim"]] = item
    return [por_data[chave] for chave in sorted(por_data)]
