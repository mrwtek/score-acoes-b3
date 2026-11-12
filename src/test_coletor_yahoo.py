"""Testes da segunda fonte de historico (Yahoo Finance) e da gravacao com fonte.

Mesmo estilo do test_historico.py:

    cd src && python test_coletor_yahoo.py

Todos os casos usam resposta sintetica e banco temporario. NADA aqui toca a
rede nem o data/acoes.db -- a sonda que toca a rede e outra coisa.
"""

import sqlite3
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import banco
import coletor_yahoo
from banco import FUSO_B3
from coletor_yahoo import _extrair_pontos, simbolo_yahoo


def epoch_de(ano, mes, dia, hora=13):
    """Epoch como o Yahoo manda: o carimbo cai dentro do pregao, nao na meia-noite.

    E a diferenca de formato que mais pode doer, porque nao da erro: converter
    com o fuso errado desloca a data em um dia, e como `data` e a chave do
    UNIQUE, o resultado seria linha duplicada em vez de excecao.
    """
    return int(datetime(ano, mes, dia, hora, tzinfo=FUSO_B3).timestamp())


def resposta(datas, fechamentos, ajustados=None, aberturas=None,
             maximas=None, minimas=None, volumes=None):
    quantidade = len(datas)
    return {
        "chart": {
            "result": [{
                "meta": {"currency": "BRL", "symbol": "TESTE3.SA"},
                "timestamp": datas,
                "indicators": {
                    "quote": [{
                        "open": aberturas if aberturas is not None else [1.0] * quantidade,
                        "high": maximas if maximas is not None else [2.0] * quantidade,
                        "low": minimas if minimas is not None else [0.5] * quantidade,
                        "close": fechamentos,
                        "volume": volumes if volumes is not None else [1000] * quantidade,
                    }],
                    "adjclose": [{
                        "adjclose": ajustados if ajustados is not None else fechamentos
                    }],
                },
            }],
            "error": None,
        }
    }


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

    def linhas(self, ticker="TESTE3"):
        conexao = sqlite3.connect(self.caminho)
        cursor = conexao.cursor()
        cursor.execute("""
            SELECT data, fechamento, fechamento_ajustado, volume, fonte
            FROM cotacoes_historicas WHERE ticker = ? ORDER BY data
        """, (ticker,))
        resultado = cursor.fetchall()
        conexao.close()
        return resultado


# ----------------------------------------------------------------- simbolo

def teste_01_sufixo_sa_e_acrescentado():
    assert simbolo_yahoo("BBAS3") == "BBAS3.SA"
    assert simbolo_yahoo(" bbas3 ") == "BBAS3.SA"


def teste_02_sufixo_nao_e_duplicado():
    assert simbolo_yahoo("BBAS3.SA") == "BBAS3.SA", "ticker que ja veio com sufixo"


# ----------------------------------------------------------------- extracao

def teste_03_extrai_um_ponto_por_pregao():
    pontos = _extrair_pontos(resposta([epoch_de(2026, 7, 28)], [41.21]))
    assert len(pontos) == 1
    ponto = pontos[0]
    assert set(ponto) == {"date", "open", "high", "low", "close", "volume",
                          "adjustedClose"}, "formato tem que ser o mesmo da brapi"
    assert ponto["close"] == 41.21


def teste_04_dia_sem_negocio_sai_da_lista():
    """close=None no meio da serie e feriado/suspensao, nao erro da fonte."""
    pontos = _extrair_pontos(resposta(
        [epoch_de(2026, 7, 28), epoch_de(2026, 7, 29), epoch_de(2026, 7, 30)],
        [41.21, None, 42.00],
    ))
    assert len(pontos) == 2, "o dia sem fechamento nao pode chegar ao banco"
    assert [p["close"] for p in pontos] == [41.21, 42.00]


def teste_05_ajustado_vem_da_lista_propria():
    pontos = _extrair_pontos(resposta(
        [epoch_de(2026, 7, 28)], [41.21], ajustados=[40.0986]
    ))
    assert pontos[0]["close"] == 41.21
    assert pontos[0]["adjustedClose"] == 40.0986, "ajustado nao pode virar o cru"


def teste_06_resposta_sem_adjclose_nao_quebra():
    bruto = resposta([epoch_de(2026, 7, 28)], [41.21])
    del bruto["chart"]["result"][0]["indicators"]["adjclose"]
    pontos = _extrair_pontos(bruto)
    assert len(pontos) == 1
    assert pontos[0]["adjustedClose"] is None, "sem ajustado e ausente, nao o cru"


def teste_07_resposta_de_erro_devolve_none():
    assert _extrair_pontos({"chart": {"result": None, "error": {"code": "Not Found"}}}) is None
    assert _extrair_pontos({}) is None


def teste_08_listas_mais_curtas_nao_estouram_indice():
    """Yahoo as vezes manda uma lista de OHLC menor que a de timestamps."""
    bruto = resposta([epoch_de(2026, 7, 28), epoch_de(2026, 7, 29)], [41.21, 42.00])
    bruto["chart"]["result"][0]["indicators"]["quote"][0]["open"] = [40.0]
    pontos = _extrair_pontos(bruto)
    assert len(pontos) == 2
    assert pontos[1]["open"] is None, "faltou abertura: ausente, nunca improvisada"


# ----------------------------------------------------------------- fuso

def teste_09_carimbo_do_meio_do_pregao_vira_a_data_certa():
    """O Yahoo carimba dentro do pregao (13h UTC-3), a brapi na meia-noite.

    As duas tem que cair no mesmo 'YYYY-MM-DD', senao a mesma sessao entra
    duas vezes no banco com datas diferentes.
    """
    do_yahoo = {"date": epoch_de(2026, 7, 28, hora=13), "close": 41.21}
    da_brapi = {"date": epoch_de(2026, 7, 28, hora=0), "close": 41.21}
    assert banco._data_do_ponto(do_yahoo) == "2026-07-28"
    assert banco._data_do_ponto(da_brapi) == "2026-07-28"


def teste_10_horario_de_verao_antigo_nao_desloca_a_data():
    """Até 2019 o Brasil tinha horario de verao (UTC-2 em janeiro).

    Como a serie do Yahoo chega a ir a 2000, converter com -03 fixo erraria o
    dia nesses meses. ZoneInfo resolve; o teste existe para nao regredir.
    """
    verao = {"date": epoch_de(2015, 1, 15, hora=13), "close": 10.0}
    assert banco._data_do_ponto(verao) == "2015-01-15"


# ----------------------------------------------------------------- gravacao

def teste_11_fonte_fica_gravada_na_linha():
    with BancoTemporario() as temporario:
        banco.salvar_cotacoes_historicas(
            "TESTE3", _extrair_pontos(resposta([epoch_de(2026, 7, 28)], [41.21])),
            fonte="yahoo",
        )
        assert temporario.linhas()[0][4] == "yahoo"


def teste_12_sem_sobrescrever_a_linha_antiga_fica():
    """Comportamento historico: INSERT OR IGNORE, backfill reexecutavel."""
    with BancoTemporario() as temporario:
        banco.salvar_cotacoes_historicas(
            "TESTE3", _extrair_pontos(resposta([epoch_de(2026, 7, 28)], [41.21])),
            fonte="brapi",
        )
        resultado = banco.salvar_cotacoes_historicas(
            "TESTE3", _extrair_pontos(resposta([epoch_de(2026, 7, 28)], [99.99])),
            fonte="yahoo",
        )
        linha = temporario.linhas()[0]
        assert linha[1] == 41.21, "sem sobrescrever, o valor antigo manda"
        assert linha[4] == "brapi"
        assert resultado.novas == 0 and resultado.atualizadas == 0


def teste_13_sobrescrever_regrava_valor_e_fonte():
    with BancoTemporario() as temporario:
        banco.salvar_cotacoes_historicas(
            "TESTE3", _extrair_pontos(resposta([epoch_de(2026, 7, 28)], [41.21])),
            fonte="brapi",
        )
        resultado = banco.salvar_cotacoes_historicas(
            "TESTE3",
            _extrair_pontos(resposta([epoch_de(2026, 7, 28)], [41.21], ajustados=[40.09])),
            fonte="yahoo", sobrescrever=True,
        )
        linha = temporario.linhas()[0]
        assert linha[2] == 40.09, "o ajustado tem que vir da nova fonte"
        assert linha[4] == "yahoo"
        assert resultado.atualizadas == 1 and resultado.novas == 0


def teste_14_contagem_separa_novas_de_regravadas():
    with BancoTemporario() as temporario:
        banco.salvar_cotacoes_historicas(
            "TESTE3", _extrair_pontos(resposta([epoch_de(2026, 7, 28)], [41.21])),
            fonte="brapi",
        )
        resultado = banco.salvar_cotacoes_historicas(
            "TESTE3",
            _extrair_pontos(resposta(
                [epoch_de(2026, 7, 28), epoch_de(2026, 7, 29), epoch_de(2026, 7, 30)],
                [41.21, 42.00, 42.50],
            )),
            fonte="yahoo", sobrescrever=True,
        )
        assert resultado.novas == 2, f"duas datas novas, veio {resultado.novas}"
        assert resultado.atualizadas == 1, f"uma regravada, veio {resultado.atualizadas}"
        assert len(temporario.linhas()) == 3


def teste_15_serie_longa_entra_inteira():
    """Nada no caminho pode ter limite de tamanho escondido."""
    with BancoTemporario() as temporario:
        datas = [epoch_de(2024, 1, 2) + dia * 86400 for dia in range(500)]
        fechamentos = [10.0 + dia * 0.01 for dia in range(500)]
        resultado = banco.salvar_cotacoes_historicas(
            "TESTE3", _extrair_pontos(resposta(datas, fechamentos)),
            fonte="yahoo", sobrescrever=True,
        )
        assert resultado.novas == 500, f"esperava 500 linhas, vieram {resultado.novas}"
        assert len(temporario.linhas()) == 500


def teste_16_ticker_e_normalizado_sem_sufixo():
    """O simbolo leva .SA para a API; o banco guarda sem, para o join bater."""
    with BancoTemporario() as temporario:
        banco.salvar_cotacoes_historicas(
            "BBAS3.SA", _extrair_pontos(resposta([epoch_de(2026, 7, 28)], [17.38])),
            fonte="yahoo",
        )
        assert temporario.linhas("BBAS3"), "deveria estar gravado como BBAS3"
        assert not temporario.linhas("BBAS3.SA")


# ----------------------------------------------------- salvaguarda do diario

def teste_17_serie_mensal_e_recusada():
    """O incidente de 12/11/2026: range=max devolveu mensal e entrou no banco.

    Reproduz a forma da resposta daquele dia -- um ponto por mes, bem formado,
    com o campo de intervalo ainda dizendo 1d. O unico sinal e o espacamento.
    """
    mensais = [{"date": epoch_de(2024, mes, 1), "close": 10.0 + mes}
               for mes in range(1, 13)]
    assert coletor_yahoo._recusar_se_agregado(mensais, "BBAS3.SA") is True


def teste_18_serie_diaria_passa():
    diarios = [{"date": epoch_de(2026, 7, 1) + dia * 86400, "close": 10.0}
               for dia in range(40)]
    assert coletor_yahoo._recusar_se_agregado(diarios, "BBAS3.SA") is False


def teste_19_fim_de_semana_nao_derruba_serie_diaria():
    """Sexta -> segunda sao 3 dias. A MEDIANA continua 1, e e por isso que a
    checagem usa mediana e nao media nem maximo."""
    datas = []
    momento = datetime(2026, 7, 6, 13, tzinfo=FUSO_B3)  # uma segunda-feira
    for semana in range(8):
        for dia_util in range(5):
            datas.append(int((momento + timedelta(
                days=semana * 7 + dia_util)).timestamp()))
    pontos = [{"date": d, "close": 10.0} for d in datas]
    assert coletor_yahoo.espacamento_mediano_em_dias(pontos) == 1
    assert coletor_yahoo._recusar_se_agregado(pontos, "BBAS3.SA") is False


def teste_20_poucos_pontos_nao_sao_julgados():
    """Com 3 pontos nao da para distinguir serie curta de serie agregada."""
    poucos = [{"date": epoch_de(2026, mes, 1), "close": 10.0} for mes in (7, 8, 9)]
    assert coletor_yahoo._recusar_se_agregado(poucos, "BBAS3.SA") is False


def teste_21_janela_vira_epoch_com_fim_do_dia_incluido():
    inicio = coletor_yahoo._para_epoch("2026-07-28")
    fim = coletor_yahoo._para_epoch("2026-07-28", fim_do_dia=True)
    assert fim - inicio == 86400, "period2 tem que cobrir o dia inteiro"


def teste_22_cabecalho_nao_identifica_o_usuario():
    """User-Agent generico: a fonte externa nao precisa saber quem esta pedindo."""
    agente = coletor_yahoo.CABECALHO["User-Agent"].lower()
    for proibido in ("@", "windows", "dimlu", "adn"):
        assert proibido not in agente, f"o User-Agent nao pode conter '{proibido}'"


# ------------------------------------------ evento corporativo nao ajustado

def teste_23_salto_de_mil_vezes_e_apontado():
    """O caso real da ISAE4 em 09/05/2006: 5.352,80 -> 1,31 no ajustado.

    Nenhuma acao cai 99,98% num dia e segue negociando normal no dia
    seguinte. E fator de desdobramento que a fonte nao aplicou para tras.
    """
    pontos = [
        {"date": epoch_de(2006, 5, 8), "close": 5352.80, "adjustedClose": 5352.80},
        {"date": epoch_de(2006, 5, 9), "close": 5.35, "adjustedClose": 1.31},
        {"date": epoch_de(2006, 5, 10), "close": 5.40, "adjustedClose": 1.33},
    ]
    achados = coletor_yahoo.saltos_suspeitos(pontos)
    assert len(achados) == 1, f"esperava 1 salto, vieram {len(achados)}"
    epoch, variacao = achados[0]
    assert epoch == epoch_de(2006, 5, 9)
    assert variacao < -0.99, f"variacao deveria ser proxima de -1, veio {variacao}"


def teste_24_dia_de_crash_de_verdade_nao_vira_suspeita():
    """26/10/2026 a BBAS3 caiu 29,33%. E muito, e e real -- nao pode ser
    confundido com erro de fonte, ou a deteccao vira ruido."""
    pontos = [
        {"date": epoch_de(2026, 10, 23), "close": 24.72, "adjustedClose": 24.72},
        {"date": epoch_de(2026, 10, 26), "close": 17.47, "adjustedClose": 17.47},
    ]
    assert coletor_yahoo.saltos_suspeitos(pontos) == []


def teste_25_serie_limpa_nao_acusa_nada():
    pontos = [{"date": epoch_de(2026, 7, 1) + dia * 86400,
               "close": 10.0 + dia * 0.1, "adjustedClose": 10.0 + dia * 0.1}
              for dia in range(30)]
    assert coletor_yahoo.saltos_suspeitos(pontos) == []


def teste_26_salto_para_cima_tambem_conta():
    """Grupamento nao ajustado vai para o outro lado."""
    pontos = [
        {"date": epoch_de(2010, 3, 1), "close": 1.00, "adjustedClose": 1.00},
        {"date": epoch_de(2010, 3, 2), "close": 10.00, "adjustedClose": 10.00},
    ]
    achados = coletor_yahoo.saltos_suspeitos(pontos)
    assert len(achados) == 1 and achados[0][1] > 8


def teste_27_fechamento_zero_nao_divide_por_zero():
    pontos = [
        {"date": epoch_de(2010, 3, 1), "close": 0.0, "adjustedClose": 0.0},
        {"date": epoch_de(2010, 3, 2), "close": 10.0, "adjustedClose": 10.0},
    ]
    assert coletor_yahoo.saltos_suspeitos(pontos) == [], "base zero nao e comparavel"


def teste_28_saltos_sao_detectados_fora_de_ordem():
    """A lista chega ordenada da API, mas a funcao nao pode depender disso."""
    pontos = [
        {"date": epoch_de(2006, 5, 10), "close": 5.40, "adjustedClose": 1.33},
        {"date": epoch_de(2006, 5, 8), "close": 5352.80, "adjustedClose": 5352.80},
        {"date": epoch_de(2006, 5, 9), "close": 5.35, "adjustedClose": 1.31},
    ]
    assert len(coletor_yahoo.saltos_suspeitos(pontos)) == 1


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

    print("\nTabela de conferencia manual -- resposta do Yahoo vs o que vai para o banco:\n")
    casos = {
        "pregao normal": ([epoch_de(2026, 7, 28)], [41.21], None),
        "com provento": ([epoch_de(2026, 7, 29)], [41.21], [40.0986]),
        "dia sem negocio": ([epoch_de(2026, 7, 30)], [None], None),
        "carimbo de 13h (Yahoo)": ([epoch_de(2026, 7, 31, 13)], [41.21], None),
        "carimbo de 0h (brapi)": ([epoch_de(2026, 7, 31, 0)], [41.21], None),
        "verao de 2015 (UTC-2)": ([epoch_de(2015, 1, 15, 13)], [10.0], None),
    }

    print(f"{'caso':26s} {'data gravada':14s} {'fechamento':>11s} {'ajustado':>10s}  destino")
    for rotulo, (datas, fechamentos, ajustados) in casos.items():
        pontos = _extrair_pontos(resposta(datas, fechamentos, ajustados))
        if not pontos:
            print(f"{rotulo:26s} {'-':14s} {str(fechamentos[0]):>11s} {'-':>10s}  DESCARTADO")
            continue
        ponto = pontos[0]
        print(f"{rotulo:26s} {banco._data_do_ponto(ponto):14s} "
              f"{ponto['close']:>11.2f} {str(ponto['adjustedClose']):>10s}  gravado")
