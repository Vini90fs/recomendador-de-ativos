"""Texto -> o que está escrito nele. Nomes fictícios."""
import random
from datetime import date

import pytest

from src.parser.extrair import extrair

HOJE = date(2026, 12, 13)


def _car(texto):
    return extrair(texto, HOJE).car


@pytest.mark.parametrize("texto", [
    "CDB Banco Aurora 110% CDI liquidez diária", "cdb banco aurora 110% cdi liquidez diaria",
    "CDB BANCO AURORA 110% DO CDI LIQUIDEZ DIÁRIA", "liquidez diária, 110 do cdi, banco aurora, cdb",
    "cdb banco aurora cdi 110 D+0", "CDB Banco Aurora 110 por cento do CDI liquides diaria",
    "CDB banco aurora 1,10 CDI d0", "Quero investir num CDB do Banco Aurora: 110%CDI, resgate imediato",
])
def test_variacoes_de_escrita_dao_a_mesma_leitura(texto):
    r = extrair(texto, HOJE)
    assert (r.car["indexador"], r.car["percentual_cdi"], r.car["liquidez_dias"]) == ("cdi", 1.1, 0)
    assert [p["tipo"] for p in r.produtos] == ["cdb"]
    assert r.nome_emissor.lower() in {"banco aurora", "num banco aurora"}


@pytest.mark.parametrize("texto, esperado", [
    ("CDI + 2%", {"indexador": "cdi", "taxa": 0.02}), ("2,5% + CDI", {"indexador": "cdi", "taxa": 0.025}),
    ("cem por cento do CDI", {"indexador": "cdi", "percentual_cdi": 1.0}),
    ("IPCA + 6,5%", {"indexador": "ipca", "taxa": 0.065}), ("ipca+6", {"indexador": "ipca", "taxa": 0.06}),
    ("IPCA+ 2035", {"indexador": "ipca", "vencimento_ano": 2035}),
    ("prefixado 13%", {"indexador": "prefixado", "taxa": 0.13}), ("pré 12,5% a.a.", {"indexador": "prefixado", "taxa": 0.125}),
    ("CDB 13% ao ano", {"indexador": "prefixado", "taxa": 0.13}), ("CDB pós-fixado", {"indexador": "cdi"}),
    ("CDB 110%", {"indexador": "cdi", "percentual_cdi": 1.1}),
    ("CDB 13%", {}),                                     # sem indexador e ambíguo: não adivinha
    ("CDB 100% selic", {"indexador": "selic"}),          # percentual de índice não é taxa
    ("CDB R$ 10.000,00 a 102% do CDI", {"indexador": "cdi", "percentual_cdi": 1.02}),
    ("tenho 5 mil reais num CDB 102% CDI", {"indexador": "cdi", "percentual_cdi": 1.02}),
])
def test_indexador_e_taxa(texto, esperado):
    assert _car(texto) == esperado


@pytest.mark.parametrize("texto, ano, completa", [
    ("CDB vencimento 2028", 2028, None), ("CDB venc. 28", 2028, None), ("CDB 2028", 2028, None),
    ("CDB 03/2029", 2029, None), ("CDB venc 06/29", 2029, None), ("CDB maio de 2028", 2028, None),
    ("CDB mai/28", 2028, None), ("CDB 15/05/2029", 2029, date(2029, 5, 15)), ("CDB 15/05/29", 2029, date(2029, 5, 15)),
    ("CDB vence em 15.05.2029", 2029, date(2029, 5, 15)), ("CDB 2029-05-15", 2029, date(2029, 5, 15)),
    ("CDB 15 de maio de 2029", 2029, date(2029, 5, 15)), ("CDB 31/02/2028", 2028, None), ("CDB 10/15/2028", 2028, None),
])
def test_vencimento(texto, ano, completa):
    r = extrair(texto, HOJE)
    assert (r.car["vencimento_ano"], r.vencimento) == (ano, completa)


@pytest.mark.parametrize("texto", ["CDB 31/02/2028", "CDB 10/15/2028", "CDB 2028 2030"])
def test_vencimento_duvidoso_gera_aviso(texto):
    assert extrair(texto, HOJE).avisos


@pytest.mark.parametrize("texto, dias", [
    ("liquidez diária", 0), ("liq. diaria", 0), ("D+0", 0), ("D+30", 30), ("d + 30", 30), ("D30", 30),
    ("resgate em 30 dias", 30), ("liquidez de 90 dias", 90), ("30 dias para resgate", 30),
    ("liquidez diária após 90 dias", 90), ("liquidez diária com carência de 6 meses", 180),
    ("sem liquidez diária", None), ("não tem liquidez", None), ("liquidez só no vencimento", None),
])
def test_liquidez(texto, dias):
    assert _car(f"CDB {texto}").get("liquidez_dias") == dias


@pytest.mark.parametrize("texto, prazo", [
    ("para reserva de emergência", 0), ("pra minha reserva", 0), ("não é para reserva de emergência", None),
    ("objetivo em 3 anos", 3), ("para usar daqui a dois anos", 2), ("preciso do dinheiro em 2029", 3),
    ("objetivo em 6 meses", 1), ("objetivo em 18 meses", 1), ("objetivo em 2026", 1),  # nunca vira reserva (0)
    ("objetivo em 2020", None),
])
def test_prazo_do_objetivo(texto, prazo):
    r = extrair(f"CDB {texto}", HOJE)
    assert r.car.get("prazo_objetivo_anos") == prazo
    assert "vencimento_ano" not in r.car and r.sobra == ""


@pytest.mark.parametrize("texto, perfil", [("sou iniciante", "iniciante"), ("estou começando a investir", "iniciante"),
                                           ("não sou iniciante", None)])
def test_perfil(texto, perfil):
    assert _car(f"{texto}, CDB").get("perfil_investidor") == perfil


@pytest.mark.parametrize("texto, tipo, isento", [
    ("LCI", "lci", True), ("lca", "lca", True), ("CRI", "cri", True), ("cra", "cra", True), ("LIG", "lig", True),
    ("CDB", "cdb", False), ("debênture", "debenture", None), ("debentura", "debenture", None), ("COE", "coe", None),
    ("poupança", "poupanca", None), ("rende fácil", "rende_facil", None), ("rendefacil", "rende_facil", None),
    ("PGBL", "pgbl", None), ("previdência privada", None, None), ("dólares", None, None),
])
def test_produtos(texto, tipo, isento):
    produtos = extrair(texto, HOJE).produtos
    assert len(produtos) == 1
    assert (produtos[0].get("tipo"), produtos[0].get("isento_ir")) == (tipo, isento)


@pytest.mark.parametrize("texto, ticker", [
    ("abcd3", "ABCD3"), ("O que acha de ABCD11?", "ABCD11"), ("abcd 11", "ABCD11"), ("fii abcd-11", "ABCD11"),
    ("a1bc3", "A1BC3"), ("ABCD4F", "ABCD4"), ("IPCA6", None), ("Aurora 11% prefixado", None), ("CDB 2028", None),
])
def test_ticker(texto, ticker):
    assert extrair(texto, HOJE).ticker == ticker


@pytest.mark.parametrize("texto, emissor, vendedor", [
    ("CDB Banco Xablau pela Aurora", "Banco Xablau", "Aurora"), ("CDB Xablau na Aurora", "Xablau", "Aurora"),
    ("CDB na Aurora", "Aurora", ""), ("CDB pela Aurora", "", "Aurora"), ("CDB do Banco Cruzeiro", "Banco Cruzeiro", ""),
    ("CDB via corretora Aurora, Banco Xablau", "", "Aurora Banco Xablau"),  # na dúvida, não afirma o emissor
])
def test_emissor_e_distribuidor(texto, emissor, vendedor):
    r = extrair(texto, HOJE)
    assert (r.nome_emissor, r.distribuidor) == (emissor, vendedor)


def test_entrada_qualquer_nunca_quebra():
    sorteio = random.Random(5)
    pedacos = ("cdb lci tesouro ipca+ cdi 110% 2028 31/31/31 d+ d+999 r$ us$ 12 meses fundo fii 11 ( [ * \\ + % , . / - ã 💸 "
               "venc pela na objetivo 99999999999999 0% nao reserva").split(" ")
    for _ in range(3000):
        extrair(" ".join(sorteio.choices(pedacos, k=sorteio.randint(0, 10))), HOJE)
    for ruim in (None, 12, [], "", "   ", "x" * 10_000, "\x00"):
        extrair(ruim, HOJE)


@pytest.mark.parametrize("texto, ticker", [("ABC111", "ABC111"), ("o que acha de xyz211?", "XYZ211")])
def test_ticker_com_numero_na_quarta_posicao(texto, ticker):
    assert extrair(texto, HOJE).ticker == ticker


@pytest.mark.parametrize("texto", [
    "cdb2028", "ipca2035", "selic2031", "lci12", "lci111", "lca211", "cdb110", "cdb111", "CDB111 CDI", "cdi110", "cdi111",
    "pre13", "pre111", "ltn2029", "ntnb2035", "lft111", "D30", "2028", "coe111"])
def test_sigla_colada_a_numero_nao_e_ticker(texto):
    assert extrair(texto, HOJE).ticker is None
