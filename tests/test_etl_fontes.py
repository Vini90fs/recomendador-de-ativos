"""Fonte que falha levanta FonteIndisponivel (regra 7 do CLAUDE.md). Sem rede: requests.get é simulado."""
import pytest
import requests

from etl.lib import fontes


class _Resp:
    def __init__(self, status, content=b"", url="https://fonte"):
        self.status_code, self.content, self.url = status, content, url
        self.text = content.decode("utf-8", "replace")


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    monkeypatch.setattr(fontes.time, "sleep", lambda s: None)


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


def test_500_tenta_de_novo_e_falha(monkeypatch):
    chamadas = _simular(monkeypatch, [_Resp(503, b"x"), _Resp(503, b"x")])
    with pytest.raises(fontes.FonteIndisponivel, match="HTTP 503"):
        fontes.baixar("u")
    assert len(chamadas) == fontes.TENTATIVAS


def test_erro_de_rede_recupera_na_segunda(monkeypatch):
    _simular(monkeypatch, [requests.ConnectionError("caiu"), _Resp(200, b"ok")])
    assert fontes.baixar("u") == b"ok"


def test_erro_de_rede_nas_duas_tentativas_falha(monkeypatch):
    chamadas = _simular(monkeypatch, [requests.ConnectionError("caiu"), requests.Timeout("lento")])
    with pytest.raises(fontes.FonteIndisponivel, match="Timeout: lento"):
        fontes.baixar("u")
    assert len(chamadas) == fontes.TENTATIVAS


def test_corpo_vazio_falha(monkeypatch):
    _simular(monkeypatch, [_Resp(200, b"  \n")])
    with pytest.raises(fontes.FonteIndisponivel, match="vazia"):
        fontes.baixar("u")
