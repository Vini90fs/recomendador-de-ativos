"""Fundos (4.2, 4.4): FIC, público-alvo restrito e liquidez ausente. Só características, nenhum nome."""
import pytest

from etl.lib.fundos import CLASSES
from src.engine import avaliar, parametros_de_linhas
from src.parser.vocabulario import CLASSES_FUNDO
from tests.conftest import ANO_REFERENCIA

RF_BOM = {"classe": "fundo", "classe_fundo": "renda_fixa", "historico_anos": 9, "liquidez_dias": 30,
          "rentab_vs_cdi_12m": 1.05, "eh_fic": False, "publico_alvo": "publico_geral"}
DI_RESERVA = {"classe": "fundo", "classe_fundo": "di", "historico_anos": 9, "liquidez_dias": 0,
              "rentab_vs_cdi_12m": 0.98, "eh_fic": False, "publico_alvo": "publico_geral",
              "emissor_segmento": "S1"}


def _avaliar(car, regras, parametros):
    r = avaliar(car, regras, parametros, ANO_REFERENCIA)
    return r, {x["regra_id"]: x for x in r["regras_disparadas"]}


@pytest.mark.parametrize("base", [RF_BOM, DI_RESERVA], ids=["renda_fixa", "di_d0"])
def test_fic_de_renda_fixa_e_aceito_com_condicao_e_a_tela_diz_que_e_fic(base, regras, parametros):
    r, ids = _avaliar({**base, "eh_fic": True}, regras, parametros)
    assert r["veredito"] == "recomenda_com_condicao"
    assert ids["R44_FIC_RENDA_FIXA"]["efeito"] == "recomenda_com_condicao"
    assert "FIC" in ids["R44_FIC_RENDA_FIXA"]["mensagem"]
    assert "a 4.4 exclui fundo de fundos" in ids["R44_FIC_RENDA_FIXA"]["mensagem"]


@pytest.mark.parametrize("classe", ["multimercado", "acoes", "cambial"])
def test_fic_de_outra_classe_fica_de_fora(classe, regras, parametros):
    r, ids = _avaliar({**RF_BOM, "classe_fundo": classe, "eh_fic": True}, regras, parametros)
    assert r["veredito"] == "nao_recomenda"
    esperada, outra = ("R44_FIC_ACOES_FORA", "R44_FIC_FORA") if classe == "acoes" else ("R44_FIC_FORA", "R44_FIC_ACOES_FORA")
    assert esperada in ids and outra not in ids and "R44_FIC_RENDA_FIXA" not in ids
    assert r["alternativa"]


def test_alternativa_do_fic_de_acoes_fala_de_acoes(regras, parametros):
    r, _ = _avaliar({**RF_BOM, "classe_fundo": "acoes", "eh_fic": True}, regras, parametros)
    assert "um fundo de ações que não seja FIC" in r["alternativa"]
    assert "três filtros da 4.6" in r["alternativa"] and "30%" in r["alternativa"]
    assert "renda fixa" not in r["alternativa"].lower()


@pytest.mark.parametrize("classe", ["multimercado", "cambial"])
def test_alternativa_do_fic_de_outra_classe_continua_de_renda_fixa(classe, regras, parametros):
    r, _ = _avaliar({**RF_BOM, "classe_fundo": classe, "eh_fic": True}, regras, parametros)
    assert r["alternativa"].startswith("Renda fixa direta (Tesouro ou CDB de banco grande)")


def test_fic_de_renda_fixa_nunca_sai_recomenda_puro(regras, parametros):
    for liquidez in (None, 0, 3, 30):
        for rentab in (None, 0.9, 1.0, 1.2):
            for prazo in (None, 0, 1, 4):
                r, _ = _avaliar({**RF_BOM, "eh_fic": True, "liquidez_dias": liquidez,
                                 "rentab_vs_cdi_12m": rentab, "prazo_objetivo_anos": prazo}, regras, parametros)
                assert r["veredito"] in ("recomenda_com_condicao", "nao_recomenda")


def test_esvaziar_o_parametro_reprova_todo_fic(regras, linhas_parametros):
    """UPDATE em gold.parametros: o comportamento do FIC muda sem código."""
    linhas = [dict(p, valor="[]") if p["chave"] == "classes_fic_aceitas" else p for p in linhas_parametros]
    r, ids = _avaliar({**RF_BOM, "eh_fic": True}, regras, parametros_de_linhas(linhas))
    assert r["veredito"] == "nao_recomenda" and "R44_FIC_FORA" in ids


def test_publico_qualificado_vira_condicao(regras, parametros):
    r, ids = _avaliar({**RF_BOM, "publico_alvo": "qualificado"}, regras, parametros)
    assert r["veredito"] == "recomenda_com_condicao"
    assert "exige perfil qualificado" in ids["R44_PUBLICO_RESTRITO"]["mensagem"]
    assert "R44_PUBLICO_RESTRITO" not in _avaliar(RF_BOM, regras, parametros)[1]


@pytest.mark.parametrize("publico", ["qualificado", "profissional"])
@pytest.mark.parametrize("classe", ["acoes", "cambial"])
def test_publico_restrito_cobre_acoes_e_cambial(classe, publico, regras, parametros):
    r, ids = _avaliar({**RF_BOM, "classe_fundo": classe, "publico_alvo": publico}, regras, parametros)
    assert r["veredito"] == "recomenda_com_condicao"
    assert f"exige perfil {publico}" in ids["R44_PUBLICO_RESTRITO"]["mensagem"]
    assert "R44_PUBLICO_RESTRITO" not in _avaliar({**RF_BOM, "classe_fundo": classe}, regras, parametros)[1]


@pytest.mark.parametrize("prazo", [None, 0, 1, 4])
@pytest.mark.parametrize("base", [RF_BOM, DI_RESERVA], ids=["renda_fixa", "di"])
def test_liquidez_nula_nunca_satisfaz_regra_de_liquidez(base, prazo, regras, parametros):
    r, ids = _avaliar({**base, "liquidez_dias": None, "prazo_objetivo_anos": prazo}, regras, parametros)
    assert r["veredito"] != "recomenda"
    assert "R44_LIQUIDEZ_AUSENTE" in ids
    assert ids["R44_LIQUIDEZ_AUSENTE"]["mensagem"].startswith("Não encontrei dados")
    assert not set(ids) & {"R42_RESERVA_FUNDO_DI", "R44_ESCADA_LIQUIDEZ_CURTA", "R44_ESCADA_LIQUIDEZ_LONGA"}
    if prazo == 0:
        assert r["veredito"] == "nao_recomenda"


@pytest.mark.parametrize("gestor, avisa", [("S1", False), ("S3", False), ("S4", True), (None, True)])
def test_gestor_fora_das_instituicoes_grandes_vira_aviso_e_nao_reprova(gestor, avisa, regras, parametros):
    """D27: quem define a instituição grande é o administrador; o gestor só gera condição."""
    r, ids = _avaliar({**DI_RESERVA, "gestor_segmento": gestor, "prazo_objetivo_anos": 0}, regras, parametros)
    assert r["veredito"] == "recomenda_com_condicao" and r["objetivo"] == "reserva de emergência"
    assert ("R42_GESTOR_FORA_DO_CADASTRO" in ids) is avisa


def test_fundo_di_sem_segmento_do_administrador_nao_serve_para_a_reserva(regras, parametros):
    """emissor_segmento nulo nunca conta como instituição grande."""
    r, ids = _avaliar({**DI_RESERVA, "emissor_segmento": None, "prazo_objetivo_anos": 0}, regras, parametros)
    assert r["veredito"] == "nao_recomenda" and "R42_RESERVA_FUNDO_DI" not in ids


# --- fundo de ações e cambial (D52) ------------------------------------------------------------------

@pytest.mark.parametrize("prazo", [None, 10])
def test_fundo_de_acoes_recomenda_com_condicao_para_aposentadoria(prazo, regras, parametros):
    r, ids = _avaliar({**RF_BOM, "classe_fundo": "acoes", "prazo_objetivo_anos": prazo}, regras, parametros)
    assert r["veredito"] == "recomenda_com_condicao"
    assert r["objetivo"] == "aposentadoria (longo prazo)"
    mensagem = ids["R44_FUNDO_ACOES"]["mensagem"]
    assert "valor for pequeno" in mensagem and "três filtros da 4.6" in mensagem and "30%" in mensagem


@pytest.mark.parametrize("extra, regra", [
    ({"prazo_objetivo_anos": 3}, "R41_RV_PRAZO_CURTO"),
    ({"perfil_investidor": "iniciante"}, "R41_INICIANTE_SO_RF"),
    ({"prazo_objetivo_anos": 0}, "R42_RESERVA_SO_PRODUTOS_ACEITOS"),
    ({"historico_anos": 2}, "R44_HISTORICO_LONGO"),
], ids=["prazo_curto", "iniciante", "reserva", "historico_curto"])
def test_bloqueios_do_fundo_de_acoes_continuam_valendo(extra, regra, regras, parametros):
    r, ids = _avaliar({**RF_BOM, "classe_fundo": "acoes", **extra}, regras, parametros)
    assert r["veredito"] == "nao_recomenda" and regra in ids
    assert r["objetivo"] is None and r["alternativa"]


def test_fundo_cambial_recomenda_com_condicao_como_ultima_etapa(regras, parametros):
    r, ids = _avaliar({**RF_BOM, "classe_fundo": "cambial"}, regras, parametros)
    assert r["veredito"] == "recomenda_com_condicao"
    assert r["objetivo"] == "dólar (última etapa da ordem de alocação)"
    assert "última etapa" in ids["R41_FUNDO_CAMBIAL"]["mensagem"]


def test_fundo_cambial_na_reserva_nao_recomenda(regras, parametros):
    r, ids = _avaliar({**RF_BOM, "classe_fundo": "cambial", "prazo_objetivo_anos": 0}, regras, parametros)
    assert r["veredito"] == "nao_recomenda" and "R42_RESERVA_SO_PRODUTOS_ACEITOS" in ids


# Toda classe de fundo que o ETL ou o parser conseguem produzir, mais o fundo sem classe.
CLASSES_POSSIVEIS = sorted({*CLASSES.values(), "di", *(c for _, c in CLASSES_FUNDO)}) + [None]


@pytest.mark.parametrize("classe", CLASSES_POSSIVEIS)
def test_nenhuma_classe_de_fundo_fica_sem_veredito(classe, regras, parametros):
    """Enunciado, seção 3: veredito em toda resposta. Só a classe informada já basta para uma regra."""
    r, _ = _avaliar({"classe": "fundo", "classe_fundo": classe}, regras, parametros)
    assert r["veredito"] != "sem_regra_aplicavel"


# --- alternativa do emissor reprovado (D52) ----------------------------------------------------------

@pytest.mark.parametrize("segmento", ["S4", None], ids=["banco_nao_grande", "emissor_sem_dados"])
def test_alternativa_do_cdb_de_liquidez_diaria_cita_reserva_e_prazo(segmento, regras, parametros):
    r, _ = _avaliar({"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": segmento, "indexador": "cdi",
                     "percentual_cdi": 1.10, "liquidez_dias": 0}, regras, parametros)
    assert r["veredito"] == "nao_recomenda"
    assert "Para a reserva: CDB de liquidez diária de banco grande ou fundo DI D+0" in r["alternativa"]
    assert "Para prazo: Tesouro ou CDB pós-fixado de banco grande" in r["alternativa"]
