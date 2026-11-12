"""
Preenche `cotacoes_historicas` com a serie longa do Yahoo Finance.

Complementa o backfill_historico.py (brapi), que no plano atual so alcanca 3
meses para quase todo ticker. Ver o cabecalho do coletor_yahoo.py para o que
foi medido antes de adotar esta fonte.

GRAVA COM sobrescrever=True, e isso e o ponto do script: ele nao esta
completando buracos, esta REFAZENDO a serie do ticker a partir de uma fonte
so. Se as linhas antigas da brapi ficassem, o fechamento ajustado do banco
teria duas bases de ajuste e o retorno no ponto da emenda seria inventado.

Uso:
    python backfill_yahoo.py                   # whitelist inteira, desde 2000
    python backfill_yahoo.py BBAS3 MXRF11      # so esses tickers
    python backfill_yahoo.py --desde 2024-01-01

NAO use range=max nesta fonte: o Yahoo agrega em mensal sem avisar. O modulo
pede a janela por data e recusa serie agregada, mas o motivo esta escrito no
cabecalho do coletor_yahoo.py.
"""
import sys
import time
from datetime import datetime

from banco import (
    FUSO_B3,
    contar_cotacoes_historicas,
    criar_tabelas,
    normalizar_ticker,
    salvar_cotacoes_historicas,
)
from coletor_yahoo import (
    INICIO_PADRAO,
    buscar_historico_yahoo,
    saltos_suspeitos,
)
from whitelist import get_whitelist

FONTE = "yahoo"

# O Yahoo nao publica limite para este endpoint. 2s entre chamadas e cortesia,
# nao exigencia: 13 tickers levam menos de 30 segundos mesmo assim.
PAUSA_ENTRE_CHAMADAS = 2.0


def backfill(tickers, desde=INICIO_PADRAO):
    total_novas = 0
    total_atualizadas = 0
    falhas = []
    suspeitos = []

    for posicao, ticker in enumerate(tickers):
        if posicao > 0:
            time.sleep(PAUSA_ENTRE_CHAMADAS)

        pontos = buscar_historico_yahoo(ticker, desde)
        if pontos is None:
            falhas.append(ticker)
            continue

        if not pontos:
            print(f"{ticker}: a API respondeu sem nenhum pregao no periodo.")
            continue

        resultado = salvar_cotacoes_historicas(
            ticker, pontos, fonte=FONTE, sobrescrever=True
        )
        total_novas += resultado.novas
        total_atualizadas += resultado.atualizadas

        avisos = []
        if resultado.descartadas:
            avisos.append(f"{resultado.descartadas} sem data ou fechamento")
        if resultado.em_andamento:
            avisos.append(f"{resultado.em_andamento} do dia em andamento")
        sem_ajuste = sum(1 for p in pontos if p.get("adjustedClose") is None)
        if sem_ajuste:
            avisos.append(f"{sem_ajuste} sem fechamento ajustado")
        sufixo = f" ({', '.join(avisos)})" if avisos else ""

        print(f"{ticker}: {len(pontos)} pregoes recebidos, {resultado.novas} novos, "
              f"{resultado.atualizadas} regravados{sufixo}")

        # Evento corporativo que a fonte nao ajustou nao da erro em lugar
        # nenhum: vira retorno de -99% no meio da serie, e tudo que cruzar
        # aquela data passa a mentir. Avisa e segue; nada e apagado.
        for epoch, variacao in saltos_suspeitos(pontos):
            data = datetime.fromtimestamp(epoch, FUSO_B3).strftime("%Y-%m-%d")
            suspeitos.append((ticker, data, variacao))
            print(f"  AVISO: {ticker} varia {variacao * 100:+.2f}% em {data}. "
                  f"Provavel desdobramento ou grupamento NAO ajustado pela "
                  f"fonte -- a serie anterior a essa data nao e comparavel "
                  f"com a de depois.")

    return total_novas, total_atualizadas, falhas, suspeitos


def imprimir_resumo():
    linhas = contar_cotacoes_historicas()
    if not linhas:
        print("\nTabela cotacoes_historicas ainda vazia.")
        return

    print(f"\n{'ticker':10s} {'linhas':>7s}  periodo no banco")
    for ticker, quantidade, primeira, ultima in linhas:
        print(f"{ticker:10s} {quantidade:7d}  {primeira} -> {ultima}")


def main():
    criar_tabelas()

    argumentos = sys.argv[1:]
    desde = INICIO_PADRAO
    if "--desde" in argumentos:
        posicao = argumentos.index("--desde")
        desde = argumentos[posicao + 1]
        argumentos = argumentos[:posicao] + argumentos[posicao + 2:]

    tickers = [normalizar_ticker(t) for t in argumentos] if argumentos else get_whitelist()

    print(f"Yahoo Finance, serie diaria desde {desde}, {len(tickers)} ticker(s).")
    print("As linhas existentes destes tickers serao REGRAVADAS com os valores "
          "do Yahoo, para a serie nao misturar duas bases de ajuste.\n")

    total_novas, total_atualizadas, falhas, suspeitos = backfill(tickers, desde)

    print(f"\n{total_novas} linha(s) nova(s), {total_atualizadas} regravada(s).")
    if falhas:
        print(f"Falharam (nada gravado): {', '.join(falhas)}")
    if suspeitos:
        print("\nSaltos suspeitos -- a serie ANTES da data nao e comparavel "
              "com a de depois:")
        for ticker, data, variacao in suspeitos:
            print(f"  {ticker:8s} {data}  {variacao * 100:+.2f}%")
        print("Nada foi apagado. Para analisar esses papeis, comece depois "
              "da data, ou use a janela comum do notebook.")

    imprimir_resumo()


if __name__ == "__main__":
    main()
