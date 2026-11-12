"""
Serie historica diaria do Yahoo Finance, como segunda fonte de precos.

POR QUE EXISTE. O plano contratado da brapi libera historico longo para tres
tickers apenas -- PETR4, VALE3 e ITUB4. Medido em 12/11/2026: com range=max
esses tres devolvem 6659, 6653 e 4335 pregoes, e todos os outros (inclusive a
carteira inteira) respondem HTTP 400 "O range nao esta disponivel no seu
plano". Com 3mo a serie fica em 63 pregoes por ticker, que e pouco para
qualquer coisa que dependa de correlacao ou de janela de 252 dias.

O endpoint chart do Yahoo entrega 1248 pregoes (5 anos) para os mesmos
tickers, de graca e sem token, com preco ajustado e em BRL.

CONFERIDO ANTES DE ADOTAR, contra os 64 pregoes que ja estavam no banco:
fechamento e volume batem exatamente (diferenca mediana 0,000%; o unico
desvio foi 0,26% num pregao da BBAS3). O ajustado NAO bate: no MXRF11 deu
1,07% de diferenca constante. Isso nao e erro de nenhuma das duas -- fator de
ajuste depende da data de referencia e de quais proventos a fonte considera.
A consequencia pratica e a regra que o banco.py documenta: serie emendada de
duas fontes cria degrau no ajustado, entao cada ticker tem uma fonte so.

ARMADILHA QUE JA MORDEU, em 12/11/2026, na primeira execucao deste modulo:
`range=max` com `interval=1d` NAO devolve serie diaria. O Yahoo agrega em
MENSAL e nao avisa -- 323 pontos de 2000 a 2026, todos em dia 1 do mes, com
o campo `interval` ainda dizendo "1d". Como a gravacao aceita qualquer data
valida, 3565 linhas mensais entraram na tabela de pregoes diarios e so foram
percebidas na conferencia. Tiveram de ser restauradas do backup.
Por isso duas coisas mudaram: a janela e pedida por `period1`/`period2`, que
respeitam o diario (6743 pontos desde 2000 na mesma BBAS3), e todo retorno
passa por _recusar_se_agregado(), que confere o espacamento entre datas antes
de devolver. Serie errada que ENTRA no banco e cara de tirar; serie errada
que nao passa da funcao custa uma mensagem de erro.

LIMITES DESTA FONTE, para decidir de olho aberto:
- e endpoint publico sem contrato. Pode mudar de formato ou parar, e nao ha
  a quem reclamar. Por isso a brapi continua sendo a fonte do dia a dia e
  este modulo cobre o historico;
- o ticker brasileiro leva sufixo `.SA` (BBAS3 -> BBAS3.SA). A conversao e
  feita aqui, e o banco continua gravando sem sufixo (normalizar_ticker);
- dia sem negocio vem com `close: null` no meio da serie. Esses pontos saem
  aqui mesmo, antes de chegar ao banco.

Uso como biblioteca:
    from coletor_yahoo import buscar_historico_yahoo
    pontos = buscar_historico_yahoo("BBAS3")              # desde 2000
    pontos = buscar_historico_yahoo("BBAS3", "2024-01-01")
"""

import statistics
from datetime import datetime, timedelta

# _buscar vem do coletor.py para nao duplicar timeout, retry e tratamento de
# status (P2-1). O efeito colateral e que importar este modulo tambem exige os
# tokens do .env, mesmo o Yahoo nao usando nenhum -- config.py falha na hora
# quando falta token, de proposito.
from coletor import _buscar

URL_YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{simbolo}"

# Inicio padrao da janela. Antes do ano 2000 a serie brasileira tem pouca
# serventia aqui (Real novo, bolsa outra), e nenhum papel da whitelist e mais
# antigo que isso na fonte. Quem quiser menos passa `desde`.
INICIO_PADRAO = "2000-01-01"

# Espacamento mediano aceitavel entre dois pontos consecutivos, em dias. Serie
# diaria da 1 (3 na virada de fim de semana, mas a MEDIANA fica em 1); serie
# semanal daria 7 e mensal da 31. O corte em 5 separa os dois mundos com folga
# para feriado.
ESPACAMENTO_MAXIMO_DIAS = 5

# Abaixo disso nao da para julgar espacamento: tres pontos de uma semana curta
# podem ter mediana alta sem a serie ser agregada.
PONTOS_MINIMOS_PARA_JULGAR = 10

# Variacao diaria a partir da qual o ponto vira suspeita de evento corporativo
# nao ajustado pela fonte. 50% num dia existe em acao real (o circuit breaker
# da B3 para o pregao bem antes disso em papel liquido), mas e raro o bastante
# para merecer um olhar. Ver saltos_suspeitos().
SALTO_SUSPEITO = 0.5

# O Yahoo recusa requisicao sem User-Agent de navegador. Deliberadamente
# generico: nao identifica a maquina, o projeto nem o usuario.
CABECALHO = {"User-Agent": "Mozilla/5.0 (compatible; analise-b3/1.0)"}

SUFIXO_B3 = ".SA"


def simbolo_yahoo(ticker):
    """BBAS3 -> BBAS3.SA. Idempotente: quem ja mandou com sufixo nao ganha dois.

    Indice nao leva sufixo: no Yahoo o Ibovespa e `^BVSP`, e `^BVSP.SA` nao
    existe. O `^` e o que distingue indice de papel.
    """
    limpo = str(ticker).strip().upper()
    if limpo.startswith("^"):
        return limpo
    return limpo if limpo.endswith(SUFIXO_B3) else limpo + SUFIXO_B3


def _extrair_pontos(resposta):
    """Resposta do chart -> lista de pontos no formato que a brapi devolve.

    Converter para o formato da brapi (e nao criar um terceiro) e o que
    permite reaproveitar banco.salvar_cotacoes_historicas() sem tocar nela:
    chaves date, open, high, low, close, volume, adjustedClose.
    """
    grafico = (resposta or {}).get("chart") or {}
    resultados = grafico.get("result")
    if not resultados:
        return None

    bloco = resultados[0]
    datas = bloco.get("timestamp") or []
    indicadores = bloco.get("indicators") or {}

    cotacao = (indicadores.get("quote") or [{}])[0]
    ajustados = (indicadores.get("adjclose") or [{}])[0].get("adjclose")

    def valor(lista, posicao):
        if not lista or posicao >= len(lista):
            return None
        return lista[posicao]

    pontos = []
    for posicao, momento in enumerate(datas):
        fechamento = valor(cotacao.get("close"), posicao)
        if momento is None or fechamento is None:
            # Dia sem negocio no meio da serie. Nao e erro da fonte e nao vale
            # carregar adiante: sem fechamento a linha nao calcula retorno.
            continue
        pontos.append({
            "date": int(momento),
            "open": valor(cotacao.get("open"), posicao),
            "high": valor(cotacao.get("high"), posicao),
            "low": valor(cotacao.get("low"), posicao),
            "close": fechamento,
            "volume": valor(cotacao.get("volume"), posicao),
            "adjustedClose": valor(ajustados, posicao),
        })
    return pontos


def espacamento_mediano_em_dias(pontos):
    """Mediana da distancia entre pregoes consecutivos. None se nao der para medir."""
    if len(pontos) < 2:
        return None
    datas = sorted(ponto["date"] for ponto in pontos)
    distancias = [(b - a) / 86400 for a, b in zip(datas, datas[1:])]
    return statistics.median(distancias)


def _recusar_se_agregado(pontos, simbolo):
    """True quando a serie claramente nao e diaria.

    Existe por causa do incidente de 12/11/2026 descrito no cabecalho: a
    resposta agregada e valida, bem formada e silenciosa. O unico sinal e o
    espacamento entre as datas.
    """
    if len(pontos) < PONTOS_MINIMOS_PARA_JULGAR:
        return False

    espacamento = espacamento_mediano_em_dias(pontos)
    if espacamento is None or espacamento <= ESPACAMENTO_MAXIMO_DIAS:
        return False

    print(f"ERRO: a serie de {simbolo} nao e diaria -- {len(pontos)} pontos com "
          f"{espacamento:.0f} dias entre eles (o esperado e 1). Nada foi devolvido. "
          f"Isso acontece com range=max, que o Yahoo agrega em mensal.")
    return True


def saltos_suspeitos(pontos, limite=SALTO_SUSPEITO):
    """Dias em que o fechamento ajustado deu um salto implausivel.

    Devolve [(data_epoch, variacao)] para cada variacao acima de `limite` em
    modulo. Serve para achar evento corporativo que a FONTE nao ajustou:
    desdobramento, grupamento, troca de ticker.

    Achado real em 12/11/2026, na primeira carga longa: a ISAE4 (ex-TRPL4)
    cai 99,98% em 09/05/2006, de ~5.352 para 5,35. Nenhuma acao cai 99,98%
    num dia e segue negociando normal no dia seguinte -- e um fator de 1000
    que o Yahoo nao aplicou para tras.

    NAO apaga nada, e isso e deliberado: o banco.py ja registra, em
    data_limite_para_historico(), um dia em que treze linhas boas foram
    apagadas por parecerem implausiveis. Aqui so se avisa; cortar a serie, se
    for o caso, e decisao de quem olha.
    """
    anteriores = sorted(pontos, key=lambda ponto: ponto["date"])
    achados = []
    for antes, depois in zip(anteriores, anteriores[1:]):
        base = antes.get("adjustedClose") or antes.get("close")
        atual = depois.get("adjustedClose") or depois.get("close")
        if not base or atual is None:
            continue
        variacao = atual / base - 1
        if abs(variacao) > limite:
            achados.append((depois["date"], variacao))
    return achados


def _para_epoch(data_iso, fim_do_dia=False):
    momento = datetime.strptime(data_iso, "%Y-%m-%d")
    if fim_do_dia:
        momento += timedelta(days=1)
    return int(momento.timestamp())


def buscar_historico_yahoo(ticker, desde=INICIO_PADRAO, ate=None):
    """Serie DIARIA do ticker entre as duas datas, ou None se a chamada falhar.

    Mesmo contrato de buscar_historico() da brapi: devolve lista (possivelmente
    vazia) em caso de sucesso e None em caso de falha, para quem chama poder
    pular um ticker sem derrubar os outros.

    A janela vai em `period1`/`period2` e nao em `range` de proposito -- ver a
    armadilha no cabecalho do modulo.
    """
    simbolo = simbolo_yahoo(ticker)
    ate = ate or datetime.now().strftime("%Y-%m-%d")

    dados = _buscar(
        URL_YAHOO.format(simbolo=simbolo),
        descricao=f"historico Yahoo de {simbolo}",
        params={
            "period1": _para_epoch(desde),
            "period2": _para_epoch(ate, fim_do_dia=True),
            "interval": "1d",
        },
        headers=CABECALHO,
    )
    if dados is None:
        return None

    pontos = _extrair_pontos(dados)
    if pontos is None:
        erro = ((dados or {}).get("chart") or {}).get("error")
        print(f"ERRO ao buscar historico Yahoo de {simbolo}: {erro}")
        return None

    if _recusar_se_agregado(pontos, simbolo):
        return None

    return pontos
