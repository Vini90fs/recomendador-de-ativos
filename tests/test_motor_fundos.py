"""Fundos (4.2, 4.4): FIC, público-alvo restrito e liquidez ausente. Só características, nenhum nome."""
import pytest

from src.engine import avaliar, parametros_de_linhas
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
    assert "R44_FIC_FORA" in ids and "R44_FIC_RENDA_FIXA" not in ids
    assert r["alternativa"]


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


def test_publico_qualificado_nao_cria_veredito_para_classe_sem_regra(regras, parametros):
    """Fundo de ações não tem regra na filosofia: a condição de público não pode virar recomendação."""
    r, _ = _avaliar({**RF_BOM, "classe_fundo": "acoes", "publico_alvo": "qualificado"}, regras, parametros)
    assert r["veredito"] == "sem_regra_aplicavel"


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


@pytest.mark.parametrize("gestor, avisa", [("S1", False), ("S3", True), (None, True)])
def test_gestor_fora_das_instituicoes_grandes_vira_aviso_e_nao_reprova(gestor, avisa, regras, parametros):
    """D27: quem define a instituição grande é o administrador; o gestor só gera condição."""
    r, ids = _avaliar({**DI_RESERVA, "gestor_segmento": gestor, "prazo_objetivo_anos": 0}, regras, parametros)
    assert r["veredito"] == "recomenda_com_condicao" and r["objetivo"] == "reserva de emergência"
    assert ("R42_GESTOR_FORA_DO_CADASTRO" in ids) is avisa


def test_fundo_di_sem_segmento_do_administrador_nao_serve_para_a_reserva(regras, parametros):
    """emissor_segmento nulo nunca conta como instituição grande."""
    r, ids = _avaliar({**DI_RESERVA, "emissor_segmento": None, "prazo_objetivo_anos": 0}, regras, parametros)
    assert r["veredito"] == "nao_recomenda" and "R42_RESERVA_FUNDO_DI" not in ids
