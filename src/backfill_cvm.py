"""
Preenche `fundamentos_trimestrais` com as demonstracoes da CVM.

Como os outros backfills, NAO e de uso unico: roda a cada temporada de
balanco (quatro vezes por ano). E tambem vale rodar de novo sobre anos
antigos de vez em quando -- companhia republica demonstracao, e a gravacao e
UPSERT justamente por isso.

O custo e download, nao cota: os ZIPs da CVM tem dezenas de MB por ano e
ficam em cache em `data/cvm_cache/` (fora do git). A primeira execucao
completa baixa ~16 anos de ITR e DFP; as seguintes so leem o disco.

FII nao entra: fundo imobiliario nao publica ITR/DFP de companhia, publica
informe mensal, que e outro conjunto de dados. Os tres FII da carteira ficam
de fora e o script avisa.

Uso:
    python backfill_cvm.py                      # whitelist, desde 2011
    python backfill_cvm.py PETR4 WEGE3          # so esses tickers
    python backfill_cvm.py --desde 2020         # janela menor (menos download)
"""
import sys

from banco import (
    contar_fundamentos_trimestrais,
    criar_tabelas,
    normalizar_ticker,
    salvar_fundamentos_trimestrais,
)
from cvm import PRIMEIRO_ANO, demonstracoes_do_ticker
from empresas import cd_cvm_de
from whitelist import get_whitelist


def backfill(tickers, primeiro_ano=PRIMEIRO_ANO):
    total_novas = 0
    total_atualizadas = 0
    sem_mapa = []

    for ticker in tickers:
        if cd_cvm_de(ticker) is None:
            sem_mapa.append(ticker)
            continue

        trimestres = demonstracoes_do_ticker(ticker, primeiro_ano)
        if not trimestres:
            print(f"{ticker}: nenhum trimestre encontrado.")
            continue

        novas, atualizadas = salvar_fundamentos_trimestrais(trimestres)
        total_novas += novas
        total_atualizadas += atualizadas

        derivados = sum(1 for t in trimestres if t["tipo"] == "DFP-4T")
        print(f"{ticker}: {len(trimestres)} trimestres "
              f"({trimestres[0]['data_fim']} a {trimestres[-1]['data_fim']}), "
              f"{novas} novos, {atualizadas} regravados, {derivados} quartos "
              f"derivados do anual")

    return total_novas, total_atualizadas, sem_mapa


def imprimir_resumo():
    linhas = contar_fundamentos_trimestrais()
    if not linhas:
        print("\nTabela fundamentos_trimestrais ainda vazia.")
        return

    print(f"\n{'ticker':10s} {'tri':>5s}  periodo coberto")
    for ticker, quantidade, primeiro, ultimo in linhas:
        print(f"{ticker:10s} {quantidade:5d}  {primeiro} -> {ultimo}")


def main():
    criar_tabelas()

    argumentos = sys.argv[1:]
    primeiro_ano = PRIMEIRO_ANO
    if "--desde" in argumentos:
        posicao = argumentos.index("--desde")
        primeiro_ano = int(argumentos[posicao + 1])
        argumentos = argumentos[:posicao] + argumentos[posicao + 2:]

    tickers = [normalizar_ticker(t) for t in argumentos] if argumentos else get_whitelist()

    print(f"CVM (ITR e DFP), desde {primeiro_ano}, {len(tickers)} ticker(s).")
    print("A primeira execucao baixa os ZIPs; as proximas leem do cache em "
          "data/cvm_cache/.\n")

    total_novas, total_atualizadas, sem_mapa = backfill(tickers, primeiro_ano)

    print(f"\n{total_novas} trimestre(s) novo(s), {total_atualizadas} regravado(s).")
    if sem_mapa:
        print(f"Sem companhia mapeada em empresas.py (FII nao publica ITR): "
              f"{', '.join(sem_mapa)}")

    imprimir_resumo()


if __name__ == "__main__":
    main()
