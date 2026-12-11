"""Dado de entrada ilegível ou de tipo errado vira ausente; o motor nunca lança exceção por isso."""
import pytest

from src.engine import avaliar
from src.engine.entrada import sanear
from tests.conftest import ANO_REFERENCIA


@pytest.mark.parametrize("campo, valor, esperado, ignorado", [
    ("vencimento_ano", "vinte e nove", None, True),
    ("vencimento_ano", "2029", 2029, False),
    ("vencimento_ano", " 2029 ", 2029, False),
    ("vencimento_ano", "2029.5", None, True),
    ("vencimento_ano", 2029.0, 2029, False),
    ("vencimento_ano", 2029.5, None, True),
    ("vencimento_ano", True, None, True),
    ("percentual_cdi", "0.9", 0.9, False),
    ("percentual_cdi", "1,1", 1.1, False),
    ("percentual_cdi", "nan", None, True),
    ("percentual_cdi", "110%", None, True),
    ("liquidez_dias", "0", 0, False),
    ("liquidez_dias", "trinta", None, True),
    ("n_inquilinos", "40", 40, False),
    ("percentual_cdi", float("nan"), None, True),
    ("percentual_cdi", 1, 1.0, False),
    ("liquidez_dias", [0], None, True),
    ("isento_ir", "sim", None, True),
    ("isento_ir", False, False, False),
    ("emissor_segmento", 1, None, True),
    ("emissor_segmento", "   ", None, True),
    ("classe", "fii", "fii", False),
    ("percentual_cdi", None, None, False),
])
def test_sanear_campo(campo, valor, esperado, ignorado):
    saida, ignorados = sanear({campo: valor})
    assert saida[campo] == esperado
    assert (campo in ignorados) is ignorado


def test_sanear_mantem_campo_fora_do_contrato():
    saida, ignorados = sanear({"observacao": 123})
    assert saida["observacao"] == 123
    assert ignorados == []


@pytest.mark.parametrize("caracteristicas", [None, "texto solto", 42, []])
def test_entrada_que_nem_e_dicionario(caracteristicas, regras, parametros):
    r = avaliar(caracteristicas, regras, parametros, ANO_REFERENCIA)
    assert r["veredito"] == "sem_regra_aplicavel"
    assert r["campos_ignorados"] == []


def test_lci_com_numeros_em_texto_e_convertida(regras, parametros):
    r = avaliar({"classe": "renda_fixa_bancaria", "tipo": "lci", "emissor_segmento": "S1", "indexador": "cdi",
                 "percentual_cdi": "0,92", "vencimento_ano": "2029", "isento_ir": True},
                regras, parametros, ANO_REFERENCIA)
    assert r["campos_ignorados"] == []
    assert r["veredito"] == "recomenda"
    assert {x["regra_id"] for x in r["regras_disparadas"]} == {"R43_FGC_BANCO_GRANDE", "R43_VARAL",
                                                                "R43_ISENTO_EQUIVALENTE_BRUTO"}
    assert r["caracteristicas"]["percentual_cdi_bruto_equiv"] == pytest.approx(1.082353, abs=1e-6)


def test_lci_com_percentual_ilegivel_segue_sem_o_percentual(regras, parametros):
    r = avaliar({"classe": "renda_fixa_bancaria", "tipo": "lci", "emissor_segmento": "S1", "indexador": "cdi",
                 "percentual_cdi": "noventa por cento", "vencimento_ano": 2029, "isento_ir": True},
                regras, parametros, ANO_REFERENCIA)
    assert r["campos_ignorados"] == ["percentual_cdi"]
    assert r["veredito"] == "recomenda_com_condicao"
    assert {x["regra_id"] for x in r["regras_disparadas"]} == {"R43_ISENTO_SEM_TAXA", "R43_FGC_BANCO_GRANDE",
                                                                "R43_VARAL"}
    assert r["caracteristicas"]["percentual_cdi_bruto_equiv"] is None


def test_tesouro_com_vencimento_ilegivel(regras, parametros):
    r = avaliar({"classe": "tesouro", "tipo": "tesouro_ipca", "indexador": "ipca", "vencimento_ano": "vinte e nove"},
                regras, parametros, ANO_REFERENCIA)
    assert r["campos_ignorados"] == ["vencimento_ano"]
    assert r["veredito"] == "recomenda_com_condicao"
    assert {x["regra_id"] for x in r["regras_disparadas"]} == {"R43_VENCIMENTO_AUSENTE"}
    assert r["regras_disparadas"][0]["mensagem"] == (
        "Não encontrei dados de vencimento deste título na base nem no texto. Condição: confirme o vencimento; "
        "o varal começa em 2 anos e vai até antes de 2040.")


def test_fii_com_contagens_numericas_em_texto(regras, parametros):
    r = avaliar({"classe": "fii", "tipo_fii": "tijolo", "n_imoveis": "12", "n_inquilinos": "40",
                 "n_regioes": "6"}, regras, parametros, ANO_REFERENCIA)
    assert r["campos_ignorados"] == []
    assert r["veredito"] == "recomenda"
    assert {x["regra_id"] for x in r["regras_disparadas"]} == {"R45_MULTI_MULTI_MULTI"}


def test_fii_com_contagens_ilegiveis(regras, parametros):
    r = avaliar({"classe": "fii", "tipo_fii": "tijolo", "n_imoveis": "muitos", "n_inquilinos": "quarenta",
                 "n_regioes": "6"}, regras, parametros, ANO_REFERENCIA)
    assert r["campos_ignorados"] == ["n_imoveis", "n_inquilinos"]
    assert r["veredito"] == "recomenda_com_condicao"
    assert {x["regra_id"] for x in r["regras_disparadas"]} == {"R45_DIVERSIFICACAO_NAO_VERIFICADA"}
