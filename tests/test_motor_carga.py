"""Carregamento de gold.regras / gold.parametros: configuração inválida gera erro claro,
com todos os problemas listados. Entradas e saídas esperadas."""
import json

import pytest

from src.engine import ConfiguracaoInvalida, carregar

PARAMS_MOTOR = [
    {"chave": "tabela_ir_regressiva", "tipo": "json",
     "valor": json.dumps([{"ate_dias": 180, "aliquota": 0.225}, {"ate_dias": None, "aliquota": 0.15}])},
    {"chave": "dias_por_ano", "tipo": "int", "valor": "365"},
    {"chave": "aliquota_ir_padrao_sem_vencimento", "tipo": "float", "valor": "0.15"},
    {"chave": "segmentos", "tipo": "json", "valor": '["S1"]'},
]
REGRA_OK = {"regra_id": "R1", "secao": "4.3", "nome": "n", "classe_alvo": "*",
            "condicao": '{"campo": "emissor_segmento", "op": "in", "param": "segmentos"}',
            "efeito": "recomenda", "objetivo": "", "mensagem": "m", "alternativa": "", "prioridade": "1",
            "ativa": "true"}


def _erros(linhas_regras, linhas_parametros) -> list[str]:
    with pytest.raises(ConfiguracaoInvalida) as exc:
        carregar(linhas_regras, linhas_parametros)
    return exc.value.erros


def test_configuracao_valida_carrega():
    regras, parametros = carregar([REGRA_OK], PARAMS_MOTOR)
    assert regras[0]["prioridade"] == 1
    assert regras[0]["ativa"] is True
    assert parametros["segmentos"] == ["S1"]


def test_seeds_reais_carregam(configuracao):
    regras, parametros = configuracao
    assert len(regras) > 0 and len(parametros) > 0


def test_parametro_com_valor_ilegivel():
    linhas = PARAMS_MOTOR + [{"chave": "ano_max_vencimento", "tipo": "int", "valor": "dois mil e quarenta"}]
    assert _erros([REGRA_OK], linhas) == [
        "parâmetro ano_max_vencimento: valor 'dois mil e quarenta' inválido para tipo 'int' "
        "(invalid literal for int() with base 10: 'dois mil e quarenta')",
    ]


def test_parametro_do_motor_ausente():
    linhas = [p for p in PARAMS_MOTOR if p["chave"] != "dias_por_ano"]
    assert _erros([REGRA_OK], linhas) == ["parâmetro obrigatório ausente: dias_por_ano"]


def test_tabela_ir_sem_faixa_final():
    linhas = [dict(p, valor='[{"ate_dias": 180, "aliquota": 0.225}]') if p["chave"] == "tabela_ir_regressiva"
              else p for p in PARAMS_MOTOR]
    assert _erros([REGRA_OK], linhas) == [
        "tabela_ir_regressiva: precisa de exatamente uma faixa final (ate_dias nulo)"]


def test_erros_de_conversao_sao_listados_antes_da_validacao():
    """Conversão (tipos das colunas) falha primeiro e lista todos os seus erros; a validação
    semântica (efeito, operadores) roda depois que a conversão passa."""
    ruim = dict(REGRA_OK, regra_id="R2", efeito="talvez", prioridade="alta", ativa="talvez",
                condicao='{"campo": "x", "op": "in", "valor": "S1"}')
    assert _erros([REGRA_OK, ruim], PARAMS_MOTOR) == [
        "R2: prioridade não é inteiro: 'alta'",
        "R2: ativa booleano ilegível: 'talvez'",
    ]


def test_regra_com_efeito_errado_e_lista_sem_lista():
    ruim = dict(REGRA_OK, regra_id="R2", efeito="talvez", condicao='{"campo": "x", "op": "in", "valor": "S1"}')
    assert _erros([REGRA_OK, ruim], PARAMS_MOTOR) == [
        "R2: efeito inválido talvez",
        "R2: operador in exige lista em valor",
    ]


def test_condicao_que_nao_e_json():
    ruim = dict(REGRA_OK, regra_id="R3", condicao="{campo: x")
    erros = _erros([ruim], PARAMS_MOTOR)
    assert len(erros) == 1 and erros[0].startswith("R3: condicao não é JSON válido")


def test_regra_nao_recomenda_sem_alternativa_e_param_inexistente():
    ruim = dict(REGRA_OK, regra_id="R4", efeito="nao_recomenda",
                condicao='{"campo": "x", "op": "gte", "param": "nao_existe"}')
    assert _erros([ruim], PARAMS_MOTOR) == [
        "R4: regra nao_recomenda sem alternativa",
        "R4: parâmetro inexistente nao_existe",
    ]
