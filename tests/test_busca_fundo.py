"""Busca de fundo por nome aproximado ou CNPJ. Catálogo fictício, termos do seed real."""
import pytest

from etl.lib.fundos import ler_ref_termos
from src.parser.busca_fundo import buscar, cnpj_digitado
from src.texto import normalizar, termos
from tests.conftest import SEEDS

REF = ler_ref_termos(SEEDS / "ref_termos_busca.csv")
EXPANSOES = dict(zip(REF["termo"], REF["expansao"]))


def _f(n, nome, cotistas):
    return {"fundo_id": str(n), "cnpj": f"{n:014d}", "nome": nome, "cotistas": cotistas,
            "nome_busca": " ".join(termos(nome, EXPANSOES))}


CATALOGO = [
    _f(1, "ALFA CORPORATIVO FI FINANCEIRO RF CRÉD PRIV LP - RESP LIMITADA", 500),
    _f(2, "ALFA LIQUIDEZ FIC DE FIF RENDA FIXA CRÉDITO PRIVADO", 9000),
    _f(3, "BETA RENDA FIXA REFERENCIADA DI FUNDO DE INVESTIMENTO", 100),
    _f(4, "GAMA FIM LONG SHORT", 50),
    _f(5, "PETRA AÇÕES FIF", None),
]


def _ids(r):
    return [f["fundo_id"] for f in r["candidatos"]]


def test_normalizacao_e_abreviacoes():
    assert normalizar("  Crédito-Privado\xa0Ações ") == "CREDITO PRIVADO ACOES"
    assert termos("Fundo Alfa RF Créd. Priv.", EXPANSOES) == ["ALFA", "RENDA", "FIXA", "CREDITO", "PRIVADO"]


def test_nome_ambiguo_devolve_os_candidatos_do_mais_ao_menos_popular():
    r = buscar("fundo Alfa Crédito Privado", CATALOGO, EXPANSOES)
    assert _ids(r) == ["2", "1"] and r["total"] == 2 and r["unico"] is False


def test_nome_que_identifica_um_so_fundo():
    r = buscar("beta referenciado di", CATALOGO, EXPANSOES)
    assert _ids(r) == ["3"] and r["unico"] is True


def test_erro_de_digitacao_acha_mas_nao_confirma_sozinho():
    r = buscar("alfa corporatvo", CATALOGO, EXPANSOES)
    assert _ids(r)[0] == "1" and r["unico"] is False


@pytest.mark.parametrize("texto", ["omega reserva", "fundo de investimento", "", "PETR9", None])
def test_sem_candidato_nao_inventa(texto):
    r = buscar(texto, CATALOGO, EXPANSOES)
    assert r["candidatos"] == [] and r["total"] == 0 and r["unico"] is False


def test_catalogo_vazio_nao_quebra():
    assert buscar("alfa", [], EXPANSOES)["candidatos"] == []


@pytest.mark.parametrize("texto", ["00.000.000/0000-04", "fundo 00000000000004"])
def test_cnpj(texto):
    r = buscar(texto, CATALOGO, EXPANSOES)
    assert r["por"] == "cnpj" and _ids(r) == ["4"] and r["unico"] is True


def test_cnpj_fora_da_base():
    assert cnpj_digitado("99.999.999/9999-99") == "99999999999999"
    assert buscar("99.999.999/9999-99", CATALOGO, EXPANSOES)["candidatos"] == []


def test_limite_de_candidatos():
    muitos = [_f(i, "ALFA RENDA FIXA", i) for i in range(1, 30)]
    r = buscar("alfa", muitos, EXPANSOES)
    assert len(r["candidatos"]) == 5 and r["total"] == 29
