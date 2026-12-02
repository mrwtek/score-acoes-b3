"""Testes da invalidacao do cache da CVM.

Roda sem pytest, no mesmo estilo dos outros scripts de teste do projeto:

    cd src && python test_cvm_cache.py

O que esta coberto, em ordem de quanto doeria errar:

1. que um ZIP republicado pelo servidor e rebaixado -- foi exatamente isso que
   falhou em silencio na temporada do 3T/2026, com o backfill dizendo
   "0 novos" enquanto quatro companhias faltavam;
2. que o ZIP que NAO mudou e reusado, inclusive quando ainda nao tem ETag
   gravado (o caso de todo cache baixado antes desta mudanca) -- senao a
   primeira execucao rebaixaria umas centenas de MB sem motivo;
3. que servidor fora do ar nao derruba o backfill: sem HEAD, o cache serve.

Nada aqui toca a rede nem o data/acoes.db: `requests.head` e `requests.get`
sao substituidos por respostas de mentira, e o cache vai para uma pasta
temporaria.
"""

import json
import tempfile
from pathlib import Path

import requests

import cvm


class RespostaFalsa:
    """O minimo de uma resposta do requests que o cvm.py le."""

    def __init__(self, status_code=200, headers=None, content=b"zip novo"):
        self.status_code = status_code
        self.headers = headers or {}
        self.content = content


class Servidor:
    """Fila de respostas + registro de quem foi chamado."""

    def __init__(self, head=None, get=None):
        self.resposta_head = head
        self.resposta_get = get
        self.chamou_head = 0
        self.chamou_get = 0

    def head(self, url, **kwargs):
        self.chamou_head += 1
        if isinstance(self.resposta_head, Exception):
            raise self.resposta_head
        return self.resposta_head

    def get(self, url, **kwargs):
        self.chamou_get += 1
        if isinstance(self.resposta_get, Exception):
            raise self.resposta_get
        return self.resposta_get


def montar(servidor, conteudo_em_cache=None, meta=None):
    """Aponta o cvm para uma pasta temporaria e para o servidor de mentira.

    Devolve (pasta, destino). O chamador fecha a pasta.
    """
    pasta = tempfile.TemporaryDirectory()
    raiz = Path(pasta.name)

    cvm.PASTA_CACHE = raiz
    cvm.CAMINHO_META_CACHE = raiz / "_cache_cvm.json"
    requests.head = servidor.head
    requests.get = servidor.get

    destino = raiz / "itr_cia_aberta_2026.zip"
    if conteudo_em_cache is not None:
        destino.write_bytes(conteudo_em_cache)
    if meta is not None:
        cvm.CAMINHO_META_CACHE.write_text(
            json.dumps(meta), encoding="utf-8")

    return pasta, destino


# --------------------------------------------------------------------------
# o caso que custou a temporada: o arquivo mudou no servidor
# --------------------------------------------------------------------------

def teste_etag_diferente_rebaixa():
    servidor = Servidor(
        head=RespostaFalsa(headers={"ETag": '"novo"', "Content-Length": "8"}),
        get=RespostaFalsa(headers={"ETag": '"novo"'}, content=b"conteudo novo"),
    )
    pasta, destino = montar(
        servidor,
        conteudo_em_cache=b"velho",
        meta={"itr_2026": {"etag": '"velho"', "tamanho": 5}},
    )
    with pasta:
        caminho = cvm.baixar_ano("ITR", 2026)
        assert servidor.chamou_get == 1, "devia ter rebaixado, e nao baixou"
        assert caminho == destino
        assert destino.read_bytes() == b"conteudo novo", \
            "o arquivo em disco continua o velho"


def teste_tamanho_diferente_sem_etag_rebaixa():
    # o caso real de 02/12/2026 no itr_2024: nenhum ETag gravado ainda, e o
    # tamanho do servidor nao bate com o do disco
    servidor = Servidor(
        head=RespostaFalsa(headers={"Content-Length": "999"}),
        get=RespostaFalsa(content=b"conteudo novo"),
    )
    pasta, destino = montar(servidor, conteudo_em_cache=b"velho")
    with pasta:
        cvm.baixar_ano("ITR", 2026)
        assert servidor.chamou_get == 1, \
            "tamanho diferente devia ter disparado o download"


# --------------------------------------------------------------------------
# o arquivo nao mudou: reusar, para nao baixar centenas de MB a toa
# --------------------------------------------------------------------------

def teste_etag_igual_reusa_cache():
    servidor = Servidor(
        head=RespostaFalsa(headers={"ETag": '"igual"', "Content-Length": "5"}),
        get=RespostaFalsa(content=b"nao devia ter baixado"),
    )
    pasta, destino = montar(
        servidor,
        conteudo_em_cache=b"velho",
        meta={"itr_2026": {"etag": '"igual"', "tamanho": 5}},
    )
    with pasta:
        caminho = cvm.baixar_ano("ITR", 2026)
        assert servidor.chamou_get == 0, "baixou de novo um arquivo igual"
        assert caminho == destino
        assert destino.read_bytes() == b"velho"


def teste_sem_meta_tamanho_igual_reusa_e_grava_meta():
    # todo ZIP baixado antes desta mudanca cai aqui: existe em disco, mas sem
    # ETag gravado. Rebaixar os 32 arquivos so para criar a meta seria ~400 MB
    servidor = Servidor(
        head=RespostaFalsa(headers={"ETag": '"abc"', "Content-Length": "5",
                                    "Last-Modified": "Sun, 29 Nov 2026 10:50:52 GMT"}),
        get=RespostaFalsa(content=b"nao devia ter baixado"),
    )
    pasta, destino = montar(servidor, conteudo_em_cache=b"velho")
    with pasta:
        cvm.baixar_ano("ITR", 2026)
        assert servidor.chamou_get == 0, \
            "tamanho igual nao devia ter disparado download"

        gravado = json.loads(cvm.CAMINHO_META_CACHE.read_text(encoding="utf-8"))
        assert gravado["itr_2026"]["etag"] == '"abc"', \
            "a meta devia ter sido criada na conferencia por tamanho"
        assert gravado["itr_2026"]["tamanho"] == 5


# --------------------------------------------------------------------------
# servidor sem resposta util: o cache serve
# --------------------------------------------------------------------------

def teste_head_sem_rede_usa_cache():
    servidor = Servidor(
        head=requests.RequestException("sem rede"),
        get=RespostaFalsa(content=b"nao devia ter baixado"),
    )
    pasta, destino = montar(servidor, conteudo_em_cache=b"velho")
    with pasta:
        caminho = cvm.baixar_ano("ITR", 2026)
        assert servidor.chamou_get == 0, "sem rede, nao e para tentar baixar"
        assert caminho == destino


def teste_head_com_erro_http_usa_cache():
    servidor = Servidor(
        head=RespostaFalsa(status_code=503),
        get=RespostaFalsa(content=b"nao devia ter baixado"),
    )
    pasta, destino = montar(servidor, conteudo_em_cache=b"velho")
    with pasta:
        caminho = cvm.baixar_ano("ITR", 2026)
        assert servidor.chamou_get == 0
        assert caminho == destino


def teste_head_sem_etag_e_sem_tamanho_usa_cache():
    servidor = Servidor(
        head=RespostaFalsa(headers={}),
        get=RespostaFalsa(content=b"nao devia ter baixado"),
    )
    pasta, destino = montar(servidor, conteudo_em_cache=b"velho")
    with pasta:
        cvm.baixar_ano("ITR", 2026)
        assert servidor.chamou_get == 0, \
            "sem nada para comparar, o certo e nao mexer no cache"


def teste_meta_corrompida_cai_no_tamanho():
    servidor = Servidor(
        head=RespostaFalsa(headers={"ETag": '"x"', "Content-Length": "5"}),
        get=RespostaFalsa(content=b"nao devia ter baixado"),
    )
    pasta, destino = montar(servidor, conteudo_em_cache=b"velho")
    with pasta:
        cvm.CAMINHO_META_CACHE.write_text("{isto nao e json", encoding="utf-8")
        cvm.baixar_ano("ITR", 2026)
        assert servidor.chamou_get == 0, \
            "meta ilegivel devia cair na comparacao por tamanho, nao rebaixar"


# --------------------------------------------------------------------------
# o resto do contrato de baixar_ano
# --------------------------------------------------------------------------

def teste_cache_ausente_baixa_e_grava_meta():
    servidor = Servidor(
        head=RespostaFalsa(headers={"ETag": '"nao devia conferir"'}),
        get=RespostaFalsa(headers={"ETag": '"novo"',
                                   "Last-Modified": "Sun, 29 Nov 2026 10:50:52 GMT"},
                          content=b"conteudo"),
    )
    pasta, destino = montar(servidor)
    with pasta:
        caminho = cvm.baixar_ano("ITR", 2026)
        assert servidor.chamou_head == 0, \
            "sem arquivo em disco nao ha o que conferir; o HEAD e desperdicio"
        assert servidor.chamou_get == 1
        assert caminho == destino

        gravado = json.loads(cvm.CAMINHO_META_CACHE.read_text(encoding="utf-8"))
        assert gravado["itr_2026"]["etag"] == '"novo"'
        assert gravado["itr_2026"]["tamanho"] == len(b"conteudo")


def teste_forcar_nao_confere_e_baixa():
    servidor = Servidor(
        head=RespostaFalsa(headers={"ETag": '"igual"', "Content-Length": "5"}),
        get=RespostaFalsa(content=b"conteudo novo"),
    )
    pasta, destino = montar(
        servidor,
        conteudo_em_cache=b"velho",
        meta={"itr_2026": {"etag": '"igual"', "tamanho": 5}},
    )
    with pasta:
        cvm.baixar_ano("ITR", 2026, forcar=True)
        assert servidor.chamou_head == 0, "forcar nao precisa conferir nada"
        assert servidor.chamou_get == 1


def teste_404_sem_cache_devolve_none():
    servidor = Servidor(get=RespostaFalsa(status_code=404))
    pasta, destino = montar(servidor)
    with pasta:
        assert cvm.baixar_ano("DFP", 2027) is None, \
            "ano nao publicado tem que devolver None, nao caminho"


def teste_erro_de_rede_no_get_devolve_o_cache_velho():
    # o HEAD disse que mudou, mas o download caiu. Dado velho vale mais que
    # nenhum: sem isso o backfill perderia ate o que ja tinha no disco
    servidor = Servidor(
        head=RespostaFalsa(headers={"ETag": '"novo"', "Content-Length": "999"}),
        get=requests.RequestException("caiu no meio"),
    )
    pasta, destino = montar(
        servidor,
        conteudo_em_cache=b"velho",
        meta={"itr_2026": {"etag": '"velho"', "tamanho": 5}},
    )
    with pasta:
        caminho = cvm.baixar_ano("ITR", 2026)
        assert caminho == destino, "devia ter devolvido o cache que ja existe"
        assert destino.read_bytes() == b"velho"


def teste_tipo_invalido_levanta():
    try:
        cvm.baixar_ano("BALANCETE", 2026)
    except ValueError:
        return
    raise AssertionError("tipo invalido tinha que levantar ValueError")


if __name__ == "__main__":
    head_real, get_real = requests.head, requests.get
    pasta_real, meta_real = cvm.PASTA_CACHE, cvm.CAMINHO_META_CACHE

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
        finally:
            requests.head, requests.get = head_real, get_real
            cvm.PASTA_CACHE, cvm.CAMINHO_META_CACHE = pasta_real, meta_real

    print(f"\n{len(testes) - falhas}/{len(testes)} testes passaram")

    print("\nTabela de conferencia manual -- o que o servidor diz, o que esta")
    print("em disco, e o que o cvm.py decide:\n")

    casos = [
        ("ETag do servidor == ETag gravado", '"abc"', '"abc"', "-", "reusa o cache"),
        ("ETag do servidor != ETag gravado", '"novo"', '"abc"', "-", "REBAIXA"),
        ("sem ETag gravado, tamanho bate", '"abc"', "(nenhum)", "igual", "reusa e grava a meta"),
        ("sem ETag gravado, tamanho difere", '"abc"', "(nenhum)", "difere", "REBAIXA"),
        ("servidor nao respondeu o HEAD", "(sem rede)", "qualquer", "-", "reusa o cache"),
        ("HEAD devolveu 503", "(erro HTTP)", "qualquer", "-", "reusa o cache"),
        ("servidor sem ETag e sem tamanho", "(nada)", "(nenhum)", "-", "reusa o cache"),
        ("arquivo nao existe em disco", "-", "-", "-", "baixa, sem conferir"),
    ]

    print(f"{'situacao':36s} {'servidor':12s} {'gravado':10s} {'tamanho':8s}  decisao")
    for rotulo, servidor_diz, gravado, tamanho, decisao in casos:
        print(f"{rotulo:36s} {servidor_diz:12s} {gravado:10s} {tamanho:8s}  {decisao}")

    print("\nPor que nao If-Modified-Since: medido em 02/12/2026, o servidor da")
    print("CVM devolve 200 mesmo com data posterior ao Last-Modified dele.")
    print("Ou seja, ignora o cabecalho condicional -- a conferencia tem que")
    print("ser feita por ETag/tamanho, no lado de ca.")
