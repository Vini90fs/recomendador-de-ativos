"""Trocar um parâmetro (o equivalente a um UPDATE em gold.parametros) muda o veredito.

O código e as regras ficam iguais; só a linha do parâmetro muda.
"""
from src.engine import avaliar, parametros_de_linhas
from tests.conftest import ANO_REFERENCIA

TESOURO_IPCA_2037 = {"classe": "tesouro", "tipo": "tesouro_ipca", "indexador": "ipca", "taxa": 0.07,
                     "vencimento_ano": 2037, "emissor_segmento": "governo"}
FUNDO_RF_101_CDI = {"classe": "fundo", "classe_fundo": "renda_fixa", "historico_anos": 7, "liquidez_dias": 30,
                    "rentab_vs_cdi_12m": 1.01, "emissor_segmento": "S1"}


def _com_update(linhas: list[dict], chave: str, valor: str) -> dict:
    """Simula UPDATE gold.parametros SET valor = <valor> WHERE chave = <chave>."""
    atualizadas = [dict(linha, valor=valor) if linha["chave"] == chave else linha for linha in linhas]
    return parametros_de_linhas(atualizadas)


def test_ano_max_vencimento_2040_para_2035_muda_veredito(regras, linhas_parametros):
    antes = avaliar(TESOURO_IPCA_2037, regras, parametros_de_linhas(linhas_parametros), ANO_REFERENCIA)
    depois = avaliar(TESOURO_IPCA_2037, regras, _com_update(linhas_parametros, "ano_max_vencimento", "2035"),
                     ANO_REFERENCIA)

    assert antes["veredito"] == "recomenda"
    assert antes["objetivo"] == "varal de vencimentos (longo prazo, IPCA+)"
    assert {x["regra_id"] for x in antes["regras_disparadas"]} == {"R43_IPCA_LONGO_PRAZO", "R43_VARAL"}

    assert depois["veredito"] == "nao_recomenda"
    assert {x["regra_id"] for x in depois["regras_disparadas"]} == {"R43_VENCIMENTO_MAXIMO"}
    assert depois["alternativa"] == "O mesmo tipo de título com vencimento anterior a 2035."


def test_piso_cdi_de_100_para_102_reprova_fundo_a_101(regras, linhas_parametros):
    antes = avaliar(FUNDO_RF_101_CDI, regras, parametros_de_linhas(linhas_parametros), ANO_REFERENCIA)
    depois = avaliar(FUNDO_RF_101_CDI, regras, _com_update(linhas_parametros, "piso_cdi_fundo_rf", "1.02"),
                     ANO_REFERENCIA)

    assert antes["veredito"] == "recomenda_com_condicao"
    assert depois["veredito"] == "nao_recomenda"
    assert {x["regra_id"] for x in depois["regras_disparadas"]} == {"R44_PISO_CDI", "R44_ESCADA_LIQUIDEZ_LONGA"}


def test_segmentos_banco_grande_incluir_s2_aprova_cdb_s2(regras, linhas_parametros):
    cdb_s2 = {"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S2", "indexador": "cdi",
              "percentual_cdi": 1.0, "liquidez_dias": 0}
    antes = avaliar(cdb_s2, regras, parametros_de_linhas(linhas_parametros), ANO_REFERENCIA)
    depois = avaliar(cdb_s2, regras, _com_update(linhas_parametros, "segmentos_banco_grande", '["S1", "S2"]'),
                     ANO_REFERENCIA)

    assert antes["veredito"] == "nao_recomenda"
    assert depois["veredito"] == "recomenda_com_condicao"
    assert depois["objetivo"] == "reserva de emergência"


def test_regra_desativada_deixa_de_disparar(regras, parametros):
    """ativa = false em gold.regras: a regra some sem mexer em código."""
    desativadas = [dict(r, ativa=False) if r["regra_id"] == "R43_VENCIMENTO_MAXIMO" else r for r in regras]
    tesouro_2045 = {"classe": "tesouro", "tipo": "tesouro_ipca", "indexador": "ipca", "vencimento_ano": 2045}

    assert avaliar(tesouro_2045, regras, parametros, ANO_REFERENCIA)["veredito"] == "nao_recomenda"
    assert avaliar(tesouro_2045, desativadas, parametros, ANO_REFERENCIA)["veredito"] == "sem_regra_aplicavel"
