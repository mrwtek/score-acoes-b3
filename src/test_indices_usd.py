"""Testes do dolar (serie 1 do SGS) como indice de nivel na tabela `indices`.

Roda sem pytest, no mesmo estilo dos outros scripts de teste do projeto:

    cd src && python test_indices_usd.py

Banco temporario e dados sinteticos. Nada aqui chama o BCB.

O teste que importa de verdade e o grupo 3: o dolar entrou com 5 anos numa
tabela onde todo o resto tem 26, e `janela_comparavel()` calcula o inicio com
um max(MIN de cada serie). Sem o filtro de CODIGOS_BENCHMARK, a janela de
comparacao do projeto inteiro encolheria 21 anos sem erro nenhum.
"""

import sqlite3
import tempfile
from pathlib import Path

import backfill_indices
import banco
import indices
from backfill_indices import inicio_da_serie
from banco import TIPO_PRECO, TIPO_TAXA_DIARIA, salvar_indices
from exportar_bi import fator_diario
from indices import (
    CODIGO_IBOV,
    CODIGO_USD,
    CODIGOS_BENCHMARK,
    INICIO_USD,
    SERIES_BCB,
    TIPOS,
    _converter_pontos_bcb,
    acumular_taxa_diaria,
    janela_comparavel,
    variacao_percentual,
)


class BancoTemporario:
    """Troca o banco de verdade por um arquivo descartavel durante o teste.

    Precisa trocar em `banco` E em `indices`: o indices.py faz
    `from paths import CAMINHO_BANCO`, entao tem a propria referencia.
    """

    def __enter__(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.caminho = Path(self.pasta.name) / "teste.db"

        self.originais = (banco.CAMINHO_BANCO, indices.CAMINHO_BANCO, banco.fazer_backup)

        banco.CAMINHO_BANCO = self.caminho
        indices.CAMINHO_BANCO = self.caminho
        banco.fazer_backup = lambda: None
        banco.criar_tabelas()
        return self

    def __exit__(self, *_):
        banco.CAMINHO_BANCO, indices.CAMINHO_BANCO, banco.fazer_backup = self.originais
        self.pasta.cleanup()
        return False

    def executar(self, sql, parametros=()):
        conexao = sqlite3.connect(self.caminho)
        resultado = conexao.execute(sql, parametros).fetchall()
        conexao.close()
        return resultado

    def gravar_precos(self, ticker, pontos):
        """Enche cotacoes_historicas direto, sem passar pelo coletor."""
        conexao = sqlite3.connect(self.caminho)
        conexao.executemany(
            "INSERT OR IGNORE INTO cotacoes_historicas "
            "(ticker, data, fechamento, fechamento_ajustado, coletado_em, fonte) "
            "VALUES (?, ?, ?, ?, '2026-12-02', 'teste')",
            [(ticker, data, valor, valor) for data, valor in pontos],
        )
        conexao.commit()
        conexao.close()


# --------------------------------------------------------------------------
# 1. Catalogo: o dolar e nivel, nao taxa
# --------------------------------------------------------------------------
def teste_01_usd_aponta_para_a_serie_1_do_sgs():
    assert SERIES_BCB.get("USD") == 1, (
        f"o dolar e a serie 1 do SGS (taxa de cambio livre, venda); "
        f"veio {SERIES_BCB.get('USD')!r}"
    )


def teste_02_usd_e_tipo_preco_e_nao_taxa_diaria():
    assert TIPOS[CODIGO_USD] == TIPO_PRECO, (
        f"dolar e nivel (reais por dolar), nao % ao dia. Marcado como "
        f"{TIPOS[CODIGO_USD]!r}, o rendimento sairia por produtorio e daria "
        f"um numero astronomico."
    )


def teste_03_usd_nao_tem_fator_diario():
    assert fator_diario(5.5686, TIPOS[CODIGO_USD]) is None, (
        "fator_diario tem que ser vazio para nivel; um 1,0 ali convidaria o "
        "DAX a multiplicar cambio como se fosse CDI"
    )


def teste_04_selic_continua_com_fator_diario():
    # Guarda contra o conserto ter vazado para o lado errado.
    assert abs(fator_diario(0.0505, TIPO_TAXA_DIARIA) - 1.000505) < 1e-9, (
        "a taxa diaria tem que continuar ganhando fator"
    )


# --------------------------------------------------------------------------
# 2. O dolar nao e benchmark de rendimento
# --------------------------------------------------------------------------
def teste_05_usd_fora_dos_codigos_de_benchmark():
    assert CODIGO_USD not in CODIGOS_BENCHMARK, (
        f"cambio nao e retorno de aplicacao; CODIGOS_BENCHMARK = {CODIGOS_BENCHMARK}"
    )


def teste_06_os_tres_benchmarks_continuam_la():
    assert set(CODIGOS_BENCHMARK) == {CODIGO_IBOV, "SELIC", "CDI"}, (
        f"IBOV, SELIC e CDI sao os benchmarks; veio {CODIGOS_BENCHMARK}"
    )


# --------------------------------------------------------------------------
# 3. A armadilha principal: serie curta encurtando a janela de todo mundo
# --------------------------------------------------------------------------
def teste_07_dolar_curto_nao_encurta_a_janela_comparavel():
    with BancoTemporario() as temporario:
        temporario.gravar_precos("PETR4", [("2000-01-03", 10.0), ("2026-11-30", 40.0)])
        for codigo in (CODIGO_IBOV,):
            salvar_indices(codigo, TIPO_PRECO,
                           [("2000-01-03", 17000.0), ("2026-11-30", 178348.0)])
        for codigo in ("SELIC", "CDI"):
            salvar_indices(codigo, TIPO_TAXA_DIARIA,
                           [("2000-01-03", 0.06), ("2026-11-30", 0.05)])

        # O dolar entra com 5 anos, como no mundo real.
        salvar_indices(CODIGO_USD, TIPO_PRECO,
                       [("2021-12-01", 5.60), ("2026-11-30", 5.55)])

        inicio, fim = janela_comparavel()

    assert inicio == "2000-01-03", (
        f"a janela comecou em {inicio}. O dolar tem 5 anos e os outros 26; se "
        f"ele contar no max(MIN), o projeto passa a comparar 2021-2026 achando "
        f"que compara 2000-2026, e nada acusa o erro."
    )
    assert fim == "2026-11-30", f"o fim deveria ser 2026-11-30; veio {fim}"


def teste_08_janela_ainda_respeita_benchmark_que_comeca_tarde():
    # O filtro nao pode ter virado "ignore o MIN de todo mundo".
    with BancoTemporario() as temporario:
        temporario.gravar_precos("PETR4", [("2000-01-03", 10.0), ("2026-11-30", 40.0)])
        salvar_indices(CODIGO_IBOV, TIPO_PRECO,
                       [("2010-05-04", 60000.0), ("2026-11-30", 178348.0)])
        salvar_indices("CDI", TIPO_TAXA_DIARIA,
                       [("2000-01-03", 0.06), ("2026-11-30", 0.05)])

        inicio, _ = janela_comparavel()

    assert inicio == "2010-05-04", (
        f"IBOV comecando em 2010 TEM que encurtar a janela -- ele e benchmark. "
        f"Veio {inicio}."
    )


# --------------------------------------------------------------------------
# 4. Piso da serie no backfill
# --------------------------------------------------------------------------
def teste_09_piso_corta_pedido_antigo_demais():
    assert inicio_da_serie(CODIGO_USD, "2000-01-03") == INICIO_USD, (
        f"pedir desde 2000 tem que cair no piso {INICIO_USD}; a serie 1 troca "
        f"de moeda em 01/07/1994 e o trecho anterior a isso nao serve"
    )


def teste_10_piso_nao_atrapalha_pedido_recente():
    assert inicio_da_serie(CODIGO_USD, "2024-06-01") == "2024-06-01", (
        "o piso corta para tras, nunca para frente: quem pede 2024 recebe 2024"
    )


def teste_11_piso_nao_toca_selic_nem_cdi():
    for nome in ("SELIC", "CDI"):
        assert inicio_da_serie(nome, "2000-01-03") == "2000-01-03", (
            f"{nome} nao tem piso e nao pode ganhar um de carona"
        )


def teste_12_so_o_dolar_tem_piso_hoje():
    assert set(backfill_indices.INICIO_MINIMO) == {CODIGO_USD}, (
        f"se outra serie ganhar piso, este teste existe para te fazer explicar "
        f"por que; hoje INICIO_MINIMO = {backfill_indices.INICIO_MINIMO}"
    )


# --------------------------------------------------------------------------
# 5. Gravacao e leitura
# --------------------------------------------------------------------------
def teste_13_usd_grava_com_tipo_preco():
    with BancoTemporario() as temporario:
        salvar_indices(CODIGO_USD, TIPOS[CODIGO_USD],
                       [("2026-11-30", 5.5501), ("2026-12-01", 5.5686)])
        linhas = temporario.executar(
            "SELECT codigo, data, valor, tipo FROM indices ORDER BY data"
        )

    assert linhas == [
        ("USD", "2026-11-30", 5.5501, "preco"),
        ("USD", "2026-12-01", 5.5686, "preco"),
    ], f"gravacao saiu diferente do esperado: {linhas}"


def teste_14_converte_o_formato_que_o_bcb_manda():
    # Resposta real da serie 1, copiada da chamada de 02/12/2026.
    bruto = [
        {"data": "30/11/2026", "valor": "5.5501"},
        {"data": "01/12/2026", "valor": "5.5686"},
    ]
    assert _converter_pontos_bcb(bruto, "USD") == [
        ("2026-11-30", 5.5501),
        ("2026-12-01", 5.5686),
    ], "data brasileira e valor em string tem que sair ISO e float"


def teste_15_rendimento_do_dolar_e_variacao_percentual():
    pontos = [("2026-11-25", 5.8825), ("2026-12-01", 5.5686)]
    resultado = variacao_percentual(pontos)
    esperado = (5.5686 - 5.8825) / 5.8825 * 100
    assert abs(resultado - esperado) < 1e-9, (
        f"esperado {esperado:.4f}%, veio {resultado:.4f}%"
    )
    assert resultado < 0, "o dolar caiu nessa janela; o sinal tem que ser negativo"


def teste_16_compor_o_dolar_como_taxa_da_absurdo():
    """Nao e teste de bug: e a razao de `tipo` existir, fixada em numero."""
    pontos = [("2026-11-30", 5.5501), ("2026-12-01", 5.5686)]
    como_taxa = acumular_taxa_diaria(pontos)
    como_nivel = variacao_percentual(pontos)

    assert como_taxa > 11.0, (
        f"tratar 5,55 como '5,55% ao dia' daria ~11% em dois dias; veio {como_taxa:.2f}%"
    )
    assert abs(como_nivel) < 1.0, (
        f"a variacao real desses dois dias e de fracao de 1%; veio {como_nivel:.4f}%"
    )


# --------------------------------------------------------------------------
# 6. A troca de moeda de 1994
# --------------------------------------------------------------------------
def teste_17_plano_real_apareceria_como_queda_de_99_por_cento():
    """Valores reais da serie 1, medidos em 02/12/2026.

    Nao e hipotese: e o que a API devolve. O teste existe para que o piso
    nunca seja removido 'para ter mais historico'.
    """
    pontos = [("1994-06-30", 2750.0000), ("1994-07-01", 1.0000)]
    queda = variacao_percentual(pontos)
    assert queda < -99.9, (
        f"a serie 1 atravessa a troca de moeda sem marca nenhuma na resposta "
        f"({queda:.2f}% num dia). Por isso INICIO_USD existe."
    )


def teste_18_o_piso_fica_depois_da_troca_de_moeda():
    assert INICIO_USD > "1994-07-01", (
        f"INICIO_USD = {INICIO_USD} tem que ficar depois do Plano Real"
    )


if __name__ == "__main__":
    testes = [valor for nome, valor in sorted(globals().items()) if nome.startswith("teste_")]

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

    print("\nTabela de conferencia manual -- por que o dolar e 'preco' e nao 'taxa_diaria':\n")
    print(f"{'serie':8s} {'tipo':13s} {'1o ponto':>10s} {'ultimo':>10s} "
          f"{'variacao %':>12s} {'produtorio %':>14s}")

    casos = [
        ("USD", TIPO_PRECO, [("a", 5.8825), ("b", 5.5686)]),
        ("IBOV", TIPO_PRECO, [("a", 160539.0), ("b", 178348.0)]),
        ("CDI", TIPO_TAXA_DIARIA, [("a", 0.0505), ("b", 0.0505)]),
    ]
    for codigo, tipo, pontos in casos:
        print(f"{codigo:8s} {tipo:13s} {pontos[0][1]:10.4f} {pontos[-1][1]:10.4f} "
              f"{variacao_percentual(pontos):12.4f} {acumular_taxa_diaria(pontos):14.4f}")

    print("\nLeia a linha do USD: a coluna certa e 'variacao %' (-5,34%).")
    print("A coluna 'produtorio %' trata 5,5686 como '5,5686% ao dia' e da +11,4%")
    print("em dois dias. E a mesma conta que o CDI precisa e o cambio nao.")
    print("\nE o motivo de INICIO_USD existir, com os numeros reais da serie 1:")
    print(f"    30/06/1994   2750,0000   (cruzeiros reais por dolar)")
    print(f"    01/07/1994      1,0000   (reais por dolar)")
    print(f"    variacao     {variacao_percentual([('a', 2750.0), ('b', 1.0)]):.2f}% num dia")
