"""Reserva de emergência (4.2): pedido para a reserva só aceita fundo DI D+0 de instituição
grande ou CDB de liquidez diária de banco grande. Entradas e saídas esperadas."""
import pytest

from src.engine import avaliar
from tests.conftest import ANO_REFERENCIA

ALTERNATIVA_RESERVA = ("Para a reserva: CDB de liquidez diária de banco grande ou fundo DI D+0 "
                       "de instituição grande.")

CASOS = [
    pytest.param(
        {"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S1", "indexador": "cdi",
         "percentual_cdi": 1.12, "vencimento_ano": 2030, "prazo_objetivo_anos": 0},
        "nao_recomenda", None, ALTERNATIVA_RESERVA,
        {"R42_RESERVA_SO_PRODUTOS_ACEITOS", "R43_FGC_BANCO_GRANDE", "R43_VARAL"},
        id="cdb_s1_sem_liquidez_diaria"),
    pytest.param(
        {"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S1", "indexador": "cdi",
         "percentual_cdi": 1.0, "prazo_objetivo_anos": 0},
        "nao_recomenda", None, ALTERNATIVA_RESERVA,
        {"R42_RESERVA_SO_PRODUTOS_ACEITOS", "R43_FGC_BANCO_GRANDE", "R43_VENCIMENTO_AUSENTE"},
        id="cdb_s1_liquidez_desconhecida"),
    pytest.param(
        {"classe": "tesouro", "tipo": "tesouro_selic", "indexador": "selic", "vencimento_ano": 2029,
         "emissor_segmento": "governo", "prazo_objetivo_anos": 0},
        "nao_recomenda", None, ALTERNATIVA_RESERVA,
        {"R42_RESERVA_SO_PRODUTOS_ACEITOS", "R43_VARAL"},
        id="tesouro_selic"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "renda_fixa", "liquidez_dias": 0, "emissor_segmento": "S1",
         "rentab_vs_cdi_12m": 1.03, "historico_anos": 6, "prazo_objetivo_anos": 0},
        "nao_recomenda", None, ALTERNATIVA_RESERVA,
        {"R42_RESERVA_SO_PRODUTOS_ACEITOS", "R44_FUNDO_RF_ACIMA_DO_PISO", "R44_ESCADA_LIQUIDEZ_CURTA"},
        id="fundo_rf_nao_di_d0"),
    pytest.param(
        {"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S1", "indexador": "cdi",
         "percentual_cdi": 1.0, "liquidez_dias": 0, "prazo_objetivo_anos": 0},
        "recomenda_com_condicao", "reserva de emergência", None,
        {"R42_RESERVA_CDB", "R43_FGC_BANCO_GRANDE"},
        id="cdb_s1_liquidez_diaria_aceito"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "di", "liquidez_dias": 0, "emissor_segmento": "S1", "gestor_segmento": "S1",
         "rentab_vs_cdi_12m": 0.98, "historico_anos": 15, "prazo_objetivo_anos": 0},
        "recomenda_com_condicao", "reserva de emergência", None,
        {"R42_RESERVA_FUNDO_DI", "R44_ESCADA_LIQUIDEZ_CURTA"},
        id="fundo_di_d0_s1_aceito"),
]


@pytest.mark.parametrize("caracteristicas, veredito, objetivo, alternativa, ids_disparados", CASOS)
def test_pedido_para_reserva(caracteristicas, veredito, objetivo, alternativa, ids_disparados, regras, parametros):
    r = avaliar(caracteristicas, regras, parametros, ANO_REFERENCIA)
    assert r["veredito"] == veredito
    assert r["objetivo"] == objetivo
    assert r["alternativa"] == alternativa
    assert {x["regra_id"] for x in r["regras_disparadas"]} == ids_disparados
