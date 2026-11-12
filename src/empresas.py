"""
Ponte entre o ticker da bolsa e a companhia na CVM.

Existe porque o cadastro da CVM (`cad_cia_aberta.csv`) identifica companhia por
CNPJ e por CD_CVM, e **nao traz o codigo de negociacao**. Nao da para ligar
BBAS3 ao arquivo do ITR sem alguem dizer qual empresa e qual.

O mapa e explicito, como o SETOR_POR_TICKER do setores.py, e pelo mesmo
motivo: casar por nome parecido funciona ate o dia em que para. "BRADESCO"
casa com BANCO BRADESCO S.A. (906) e tambem com BRADESCO LEASING (19640);
"VALE" casa com VALE S.A. e com qualquer companhia que tenha "vale" no nome.
Errar aqui nao da excecao -- da o balanco da empresa errada.

Os codigos foram lidos do cadastro da CVM em 12/11/2026, so entre companhias
com SIT = ATIVO.

Ticker novo na whitelist precisa entrar aqui para ter fundamento historico.
Sem entrada, `cd_cvm_de()` devolve None e o backfill pula o papel avisando --
o lado seguro do erro, que e ficar sem dado em vez de ficar com dado errado.
"""

# FII nao entra aqui: fundo imobiliario nao publica ITR/DFP de companhia, e
# sim o informe mensal, que mora em outro conjunto de dados da CVM e tem
# estrutura propria. Ver ESTADO.md.
CD_CVM_POR_TICKER = {
    "BBAS3": 1023,    # BANCO DO BRASIL S.A.
    "BBDC4": 906,     # BANCO BRADESCO S.A. (nao confundir com Bradesco Leasing, 19640)
    "BBSE3": 23159,   # BB SEGURIDADE PARTICIPACOES S.A.
    "FIQE3": 26050,   # UNIFIQUE TELECOMUNICACOES S.A.
    "ISAE4": 18376,   # ISA ENERGIA BRASIL S.A. (ex-ISA CTEEP, ex-TRPL4)
    "ITSA4": 7617,    # ITAUSA S.A.
    "ITUB4": 19348,   # ITAU UNIBANCO HOLDING S.A.
    "PETR4": 9512,    # PETROLEO BRASILEIRO S.A. - PETROBRAS
    "VALE3": 4170,    # VALE S.A.
    "WEGE3": 5410,    # WEG SA
}


def cd_cvm_de(ticker):
    """Codigo CVM do ticker, ou None se ele nao estiver no mapa."""
    return CD_CVM_POR_TICKER.get(str(ticker).strip().upper())


def ticker_de(cd_cvm):
    """Caminho inverso, para rotular a linha que veio do arquivo da CVM."""
    for ticker, codigo in CD_CVM_POR_TICKER.items():
        if codigo == cd_cvm:
            return ticker
    return None


def tickers_sem_cd_cvm(tickers):
    """Quais dos tickers dados nao tem companhia mapeada. Para avisar."""
    return sorted(t for t in tickers if cd_cvm_de(t) is None)
