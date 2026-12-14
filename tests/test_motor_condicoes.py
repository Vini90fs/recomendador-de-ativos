"""Gramática das condições e integridade dos seeds: entradas e saídas esperadas."""
import re

import pytest

from src.engine import RegraInvalida, avaliar_condicao, validar
from src.engine.derivados import CAMPOS_DERIVADOS
from src.engine.entrada import _CONVERSORES as CAMPOS_ENTRADA

PARAMS = {"lista": ["S1"], "limite": 10}


@pytest.mark.parametrize("cond, carac, esperado", [
    ({"campo": "x", "op": "eq", "valor": "abc"}, {"x": "ABC "}, True),
    ({"campo": "x", "op": "ne", "valor": "abc"}, {"x": "abd"}, True),
    ({"campo": "x", "op": "in", "param": "lista"}, {"x": "s1"}, True),
    ({"campo": "x", "op": "nin", "param": "lista"}, {"x": "S4"}, True),
    ({"campo": "x", "op": "gt", "param": "limite"}, {"x": 11}, True),
    ({"campo": "x", "op": "gte", "param": "limite"}, {"x": 10}, True),
    ({"campo": "x", "op": "lt", "param": "limite"}, {"x": 10}, False),
    ({"campo": "x", "op": "lte", "param": "limite"}, {"x": 10}, True),
    ({"campo": "x", "op": "is_null"}, {}, True),
    ({"campo": "x", "op": "not_null"}, {"x": 0}, True),
    # campo ausente nunca satisfaz comparação
    ({"campo": "x", "op": "eq", "valor": None}, {}, False),
    ({"campo": "x", "op": "ne", "valor": "abc"}, {}, False),
    ({"campo": "x", "op": "nin", "param": "lista"}, {}, False),
    ({"campo": "x", "op": "lt", "param": "limite"}, {"x": None}, False),
    # tipos incomparáveis não quebram
    ({"campo": "x", "op": "gt", "param": "limite"}, {"x": "muito"}, False),
    # combinadores
    ({"todas": []}, {}, True),
    ({"alguma": []}, {}, False),
    ({"todas": [{"campo": "x", "op": "eq", "valor": 1}, {"campo": "y", "op": "eq", "valor": 2}]}, {"x": 1, "y": 2}, True),
    ({"todas": [{"campo": "x", "op": "eq", "valor": 1}, {"campo": "y", "op": "eq", "valor": 2}]}, {"x": 1, "y": 3}, False),
    ({"alguma": [{"campo": "x", "op": "eq", "valor": 1}, {"campo": "y", "op": "eq", "valor": 2}]}, {"x": 0, "y": 2}, True),
    ({"nao": {"campo": "x", "op": "eq", "valor": 1}}, {"x": 2}, True),
    ({"todas": [{"alguma": [{"campo": "x", "op": "is_null"}, {"campo": "x", "op": "gt", "valor": 5}]},
                {"nao": {"campo": "y", "op": "in", "param": "lista"}}]}, {"x": 7, "y": "S2"}, True),
])
def test_avaliar_condicao(cond, carac, esperado):
    assert avaliar_condicao(cond, carac, PARAMS) is esperado


@pytest.mark.parametrize("cond", [
    {"campo": "x", "op": "eq", "param": "nao_existe"},
    {"campo": "x", "op": "parecido", "valor": 1},
    {"campo": "x", "op": "in", "valor": "S1"},
    {"qualquer": 1},
])
def test_condicao_mal_formada_e_erro_de_configuracao(cond):
    with pytest.raises(RegraInvalida):
        avaliar_condicao(cond, {"x": "S1"}, PARAMS)


def test_seeds_sao_validos(regras, parametros):
    assert validar(regras, parametros) == []


def test_seeds_cobrem_todas_as_secoes_da_filosofia(regras):
    assert {r["secao"] for r in regras} == {"4.1", "4.2", "4.3", "4.4", "4.5", "4.6"}


def _numeros_fixos(texto: str) -> list[str]:
    sem_placeholders = re.sub(r"\{[^}]*\}", "", texto or "")
    sem_secoes = re.sub(r"\b4\.[1-6]\b", "", sem_placeholders)
    # "12 meses" é a janela fixa do campo rentab_vs_cdi_12m, não um parâmetro.
    sem_janela = sem_secoes.replace("12 meses", "")
    return re.findall(r"\d+", sem_janela)


def test_textos_das_regras_sem_numero_fixo(regras):
    achados = {(r["regra_id"], col): _numeros_fixos(r.get(col))
               for r in regras for col in ("nome", "mensagem", "alternativa", "objetivo")}
    assert {k: v for k, v in achados.items() if v} == {}


def test_placeholders_das_regras_existem(regras, parametros):
    conhecidos = set(parametros) | set(CAMPOS_ENTRADA) | set(CAMPOS_DERIVADOS)
    usados = {(r["regra_id"], nome) for r in regras for col in ("mensagem", "alternativa")
              for nome in re.findall(r"\{(\w+)", r.get(col) or "")}
    assert {u for u in usados if u[1] not in conhecidos} == set()


def _usa_is_null(cond) -> bool:
    if isinstance(cond, dict):
        return cond.get("op") == "is_null" or any(_usa_is_null(v) for v in cond.values())
    if isinstance(cond, list):
        return any(_usa_is_null(v) for v in cond)
    return False


def test_regra_de_dado_ausente_diz_que_nao_encontrou(regras):
    sem_aviso = {r["regra_id"] for r in regras
                 if _usa_is_null(r["condicao"]) and not r["mensagem"].startswith("Não encontrei dados")}
    assert sem_aviso == set()


def test_regra_de_dado_ausente_nunca_recomenda_pleno(regras):
    plenas = {r["regra_id"] for r in regras if _usa_is_null(r["condicao"]) and r["efeito"] == "recomenda"}
    assert plenas == set()


def test_regras_derivadas_citam_a_propria_secao(regras):
    derivadas = {r["regra_id"]: (r["secao"], r["nome"]) for r in regras if r["nome"].startswith("Regra derivada")}
    assert {rid for rid, (secao, nome) in derivadas.items() if secao not in nome.split(":")[0]} == set()
    assert set(derivadas) == {
        "R43_ANTES_DO_VARAL", "R43_FGC_EMISSOR_SEM_DADOS", "R43_INDEXADOR_AUSENTE",
        "R43_CREDITO_PRIVADO_SEM_DADOS", "R43_VENCIMENTO_AUSENTE", "R43_ISENTO_SEM_TAXA",
        "R44_FUNDO_RF_ACIMA_DO_PISO", "R44_FUNDO_SEM_DADOS", "R44_FIC_RENDA_FIXA", "R44_PUBLICO_RESTRITO",
        "R44_LIQUIDEZ_AUSENTE", "R43_TITULO_VENCIDO", "R43_VENCE_DEPOIS_DO_OBJETIVO",
        "R43_LIQUIDEZ_DIARIA_SEM_VENCIMENTO", "R43_PISO_CDI_BANCARIA", "R43_PISO_CDI_BANCARIA_ISENTO",
        "R44_FUNDO_SEM_CLASSE", "R44_FII_FUNDO_DE_FUNDOS", "R45_TIPO_NAO_DEFINIDO", "R42_GESTOR_FORA_DO_CADASTRO",
        "R45_TIJOLO_SEM_DIVERSIFICACAO", "R45_DIVERSIFICACAO_NAO_VERIFICADA",
        "R43_TESOURO_FORA_DA_BASE", "R44_FUNDO_ACOES", "R41_FUNDO_CAMBIAL", "R44_FUNDO_CREDITO_PRIVADO",
    }


def test_validar_aponta_erros():
    regras = [
        {"regra_id": "A", "secao": "4.3", "nome": "n", "efeito": "nao_recomenda", "mensagem": "m",
         "prioridade": 1, "condicao": {"campo": "x", "op": "eq", "param": "inexistente"}},
        {"regra_id": "A", "secao": "4.3", "nome": "n", "efeito": "talvez", "mensagem": "m",
         "prioridade": 1, "condicao": {"campo": "x", "op": "eq", "valor": 1}},
    ]
    assert validar(regras, {}) == [
        "A: regra nao_recomenda sem alternativa",
        "A: parâmetro inexistente inexistente",
        "A: regra_id duplicado",
        "A: efeito inválido talvez",
    ]
