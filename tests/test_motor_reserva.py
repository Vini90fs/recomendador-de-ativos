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


# --- piso do fundo DI D+0 na reserva e bancos S1 a S3 (D56) ------------------------------------------------

DI_D0 = {"classe": "fundo", "classe_fundo": "di", "liquidez_dias": 0, "emissor_segmento": "S1", "gestor_segmento": "S1",
         "historico_anos": 15}


@pytest.mark.parametrize("rentab, prazo, veredito, objetivo, deve, nao_deve", [
    pytest.param(0.85, 0, "nao_recomenda", None, {"R42_RESERVA_SO_PRODUTOS_ACEITOS", "R44_PISO_CDI"},
                 {"R42_RESERVA_FUNDO_DI"}, id="85_na_reserva"),
    pytest.param(0.85, None, "nao_recomenda", None, {"R44_PISO_CDI"}, {"R42_RESERVA_FUNDO_DI"}, id="85_sem_prazo"),
    pytest.param(0.90, 0, "recomenda_com_condicao", "reserva de emergência", {"R42_RESERVA_FUNDO_DI"},
                 {"R44_PISO_CDI", "R42_RESERVA_SO_PRODUTOS_ACEITOS"}, id="90_exato_passa"),
    pytest.param(0.95, 0, "recomenda_com_condicao", "reserva de emergência", {"R42_RESERVA_FUNDO_DI"},
                 {"R44_PISO_CDI", "R42_RESERVA_SO_PRODUTOS_ACEITOS"}, id="95"),
    pytest.param(None, 0, "recomenda_com_condicao", "reserva de emergência",
                 {"R42_RESERVA_FUNDO_DI", "R44_FUNDO_SEM_DADOS"}, {"R44_PISO_CDI"}, id="rentabilidade_ausente"),
])
def test_fundo_di_d0_de_instituicao_grande_na_reserva_tem_piso_proprio(rentab, prazo, veredito, objetivo, deve, nao_deve,
                                                                      regras, parametros):
    r = avaliar({**DI_D0, "rentab_vs_cdi_12m": rentab, "prazo_objetivo_anos": prazo}, regras, parametros, ANO_REFERENCIA)
    ids = {x["regra_id"] for x in r["regras_disparadas"]}
    assert r["veredito"] == veredito and r["objetivo"] == objetivo
    assert deve <= ids and not (nao_deve & ids)


def test_mensagem_do_piso_da_reserva_vem_do_parametro(regras, parametros):
    r = avaliar({**DI_D0, "rentab_vs_cdi_12m": 0.85}, regras, parametros, ANO_REFERENCIA)
    mensagem = next(x["mensagem"] for x in r["regras_disparadas"] if x["regra_id"] == "R44_PISO_CDI")
    assert "pelo menos 90%" in mensagem and "100%" in mensagem


def test_fundo_com_administrador_s3_serve_a_reserva(regras, parametros):
    """Administrador S3 (ex.: BNP Paribas, D56) conta como instituição grande: 100,9% do CDI e D+0."""
    r = avaliar({**DI_D0, "emissor_segmento": "S3", "gestor_segmento": "S3", "rentab_vs_cdi_12m": 1.009,
                 "prazo_objetivo_anos": 0}, regras, parametros, ANO_REFERENCIA)
    assert r["veredito"] == "recomenda_com_condicao" and r["objetivo"] == "reserva de emergência"
    assert {x["regra_id"] for x in r["regras_disparadas"]} >= {"R42_RESERVA_FUNDO_DI"}


def test_cdb_de_banco_s3_com_liquidez_diaria_serve_a_reserva(regras, parametros):
    """CDB de banco S3 (ex.: Inter, D56): reserva aceita e FGC não reprova."""
    r = avaliar({"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S3", "indexador": "cdi",
                 "percentual_cdi": 1.10, "liquidez_dias": 0, "prazo_objetivo_anos": 0}, regras, parametros, ANO_REFERENCIA)
    ids = {x["regra_id"] for x in r["regras_disparadas"]}
    assert r["veredito"] == "recomenda_com_condicao" and r["objetivo"] == "reserva de emergência"
    assert {"R42_RESERVA_CDB", "R43_FGC_BANCO_GRANDE"} <= ids and "R43_FGC_NAO_E_CARTA_BRANCA" not in ids
