"""Fonte que falha levanta FonteIndisponivel (regra 7 do CLAUDE.md). Sem rede: requests.get é simulado."""
import pytest
import requests

from etl.lib import fontes
from etl.lib.transforma import parse_sgs, parse_tesouro_csv


class _Resp:
    def __init__(self, status, content=b"", url="https://fonte"):
        self.status_code, self.content, self.url = status, content, url
        self.text = content.decode("utf-8", "replace")


class _Relogio:
    """Substitui o módulo time em fontes: a espera só avança o relógio simulado."""
    def __init__(self):
        self.agora, self.esperas = 0.0, []

    def monotonic(self):
        return self.agora

    def sleep(self, s):
        self.esperas.append(s)
        self.agora += s


@pytest.fixture(autouse=True)
def relogio(monkeypatch):
    r = _Relogio()
    monkeypatch.setattr(fontes, "time", r)
    return r


def _simular(monkeypatch, respostas):
    chamadas = []

    def get(url, **kw):
        chamadas.append(url)
        r = respostas[min(len(chamadas), len(respostas)) - 1]
        if isinstance(r, Exception):
            raise r
        return r
    monkeypatch.setattr(fontes.requests, "get", get)
    return chamadas


def test_200_devolve_corpo(monkeypatch):
    _simular(monkeypatch, [_Resp(200, b"[]x")])
    assert fontes.baixar("u") == b"[]x"


def test_404_falha_sem_nova_tentativa(monkeypatch):
    chamadas = _simular(monkeypatch, [_Resp(404, b"not found")])
    with pytest.raises(fontes.FonteIndisponivel, match="HTTP 404"):
        fontes.baixar("u")
    assert len(chamadas) == 1


# Começo exato do corpo que o SGS devolveu com status 200 em 12/12/2026 (run 239975313871368 do Job).
PAGINA_SGS = (b'<?xml version="1.0" encoding="pt-br"?>\r\n'
              b'<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Strict//EN"\r\n'
              b'  "http://www.w3.org/TR/xhtml1/DTD/xhtml1-strict.dtd">\r\n'
              b'<html xmlns="http://www.w3.org/1999/xhtml" lan')
BOM = b"\xef\xbb\xbf"
HTML = b"\r\n<html>\n<head></head><body>Requisicao invalida</body></html>"


@pytest.mark.parametrize("resposta, trecho", [
    (_Resp(503, b"x"), "HTTP 503"),
    (_Resp(502, b"x"), "HTTP 502"),
    (_Resp(200, PAGINA_SGS), "HTTP 200 com página de erro"),
    (_Resp(200, HTML), "HTTP 200 com página de erro"),
    (_Resp(200, BOM + b" \r\n" + PAGINA_SGS), "HTTP 200 com página de erro"),
    (_Resp(200, b"\n " + BOM + PAGINA_SGS), "HTTP 200 com página de erro"),
    (requests.Timeout("lento"), "Timeout: lento"),
])
def test_falha_em_todas_as_tentativas_levanta(monkeypatch, relogio, resposta, trecho):
    chamadas = _simular(monkeypatch, [resposta])
    with pytest.raises(fontes.FonteIndisponivel, match=trecho):
        fontes.baixar("u")
    assert len(chamadas) == 5
    assert relogio.esperas == [10, 20, 40, 80]


@pytest.mark.parametrize("falha", [_Resp(503, b"x"), _Resp(502, b"x"), _Resp(200, PAGINA_SGS)])
def test_recupera_na_quinta_tentativa(monkeypatch, falha):
    chamadas = _simular(monkeypatch, [falha] * 4 + [_Resp(200, b"[]")])
    assert fontes.baixar("u") == b"[]"
    assert len(chamadas) == 5


JSON_SGS = b'[{"data":"04/01/2016","valor":"0.052496"},{"data":"05/01/2016","valor":"0.052496"}]'
CSV_TESOURO = (b"Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;Taxa Venda Manha;PU Compra Manha;"
               b"PU Venda Manha;PU Base Manha\r\nTesouro Selic;01/03/2027;10/12/2026;0,06;0,07;20487,74;20476,80;20476,80\r\n")


@pytest.mark.parametrize("inicio", [b"", BOM, b"\r\n "])
@pytest.mark.parametrize("corpo", [JSON_SGS, CSV_TESOURO])
def test_dado_valido_nao_e_pagina_de_erro(monkeypatch, relogio, inicio, corpo):
    chamadas = _simular(monkeypatch, [_Resp(200, inicio + corpo)])
    assert fontes.baixar("u") == inicio + corpo  # devolvido intacto
    assert len(chamadas) == 1 and relogio.esperas == []


def test_json_e_csv_validos_sao_lidos_pelo_parse(monkeypatch):
    _simular(monkeypatch, [_Resp(200, JSON_SGS), _Resp(200, CSV_TESOURO)])
    assert len(parse_sgs(fontes.baixar("u"))) == 2
    assert len(parse_tesouro_csv(fontes.baixar("u"))) == 1


def test_prazo_total_limita_o_pior_caso(monkeypatch, relogio):
    timeouts = []

    def get(url, timeout, **kw):  # servidor que segura a conexão até o timeout
        timeouts.append(timeout)
        relogio.agora += timeout
        raise requests.Timeout("lento")
    monkeypatch.setattr(fontes.requests, "get", get)
    with pytest.raises(fontes.FonteIndisponivel, match="Timeout"):
        fontes.baixar("u")
    assert timeouts == [120, 120, 30]  # 120 + 10 + 120 + 20 + 30 = 300 s
    assert relogio.agora == fontes.PRAZO_TOTAL_S


def test_erro_de_rede_recupera_na_segunda(monkeypatch):
    _simular(monkeypatch, [requests.ConnectionError("caiu"), _Resp(200, b"ok")])
    assert fontes.baixar("u") == b"ok"


def test_corpo_vazio_falha(monkeypatch):
    _simular(monkeypatch, [_Resp(200, b"  \n")])
    with pytest.raises(fontes.FonteIndisponivel, match="vazia"):
        fontes.baixar("u")
