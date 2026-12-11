"""Converte e valida linhas de gold.regras / gold.parametros (ou dos seeds CSV).

Puro: recebe linhas já lidas (dicts de strings ou valores nativos) e devolve
estruturas tipadas. Quem lê do Databricks ou do CSV é outra camada.

Use `carregar(linhas_regras, linhas_parametros)`: converte, valida e levanta
`ConfiguracaoInvalida` com todos os erros encontrados. Erro de configuração é
sempre da tabela de regras/parâmetros, nunca do dado digitado pelo usuário
(esse é saneado em entrada.py e nunca levanta exceção).
"""
from __future__ import annotations

import json

from .avaliador import EFEITOS, OPERADORES, RegraInvalida

TIPOS_PARAMETRO = ("int", "float", "str", "bool", "json")
_VERDADEIROS = {"true", "1", "sim", "yes"}
_FALSOS = {"false", "0", "nao", "não", "no"}
# Parâmetros que o próprio motor usa (derivados.py), além dos citados pelas regras.
PARAMETROS_DO_MOTOR = ("tabela_ir_regressiva", "dias_por_ano", "aliquota_ir_padrao_sem_vencimento")
_OPS_LISTA = ("in", "nin")


class ConfiguracaoInvalida(RegraInvalida):
    """gold.regras ou gold.parametros com erro. `erros` lista todos os problemas."""

    def __init__(self, erros: list[str]):
        self.erros = list(erros)
        super().__init__("configuração de regras inválida:\n- " + "\n- ".join(self.erros))


def _vazio_para_none(v):
    return None if v is None or (isinstance(v, str) and v.strip() == "") else v


def _bool(v) -> bool:
    if isinstance(v, bool):
        return v
    texto = str(v).strip().lower()
    if texto in _VERDADEIROS:
        return True
    if texto in _FALSOS:
        return False
    raise ValueError(f"booleano ilegível: {v!r}")


def converter_parametro(valor, tipo: str):
    if tipo not in TIPOS_PARAMETRO:
        raise RegraInvalida(f"tipo de parâmetro desconhecido: {tipo}")
    if tipo == "int":
        return int(valor)
    if tipo == "float":
        return float(valor)
    if tipo == "bool":
        return _bool(valor)
    if tipo == "json":
        return json.loads(valor) if isinstance(valor, str) else valor
    return str(valor)


def parametros_de_linhas(linhas: list[dict]) -> dict:
    """[{chave, valor, tipo, descricao}] -> {chave: valor tipado}. Levanta ConfiguracaoInvalida."""
    parametros, erros = {}, []
    for linha in linhas:
        chave = linha.get("chave")
        if not chave:
            erros.append(f"parâmetro sem chave: {linha}")
            continue
        if chave in parametros:
            erros.append(f"parâmetro duplicado: {chave}")
            continue
        try:
            parametros[chave] = converter_parametro(linha.get("valor"), linha.get("tipo"))
        except (ValueError, TypeError, RegraInvalida) as e:
            erros.append(f"parâmetro {chave}: valor {linha.get('valor')!r} inválido para tipo "
                         f"{linha.get('tipo')!r} ({e})")
    if erros:
        raise ConfiguracaoInvalida(erros)
    return parametros


def regras_de_linhas(linhas: list[dict]) -> list[dict]:
    """Linhas de gold.regras -> regras tipadas. Levanta ConfiguracaoInvalida."""
    regras, erros = [], []
    for linha in linhas:
        r = {k: _vazio_para_none(v) for k, v in linha.items()}
        rid = r.get("regra_id") or "<sem id>"
        cond = r.get("condicao")
        try:
            r["condicao"] = json.loads(cond) if isinstance(cond, str) else cond
        except json.JSONDecodeError as e:
            erros.append(f"{rid}: condicao não é JSON válido ({e})")
        try:
            r["prioridade"] = int(r.get("prioridade"))
        except (ValueError, TypeError):
            erros.append(f"{rid}: prioridade não é inteiro: {r.get('prioridade')!r}")
        try:
            r["ativa"] = _bool(r["ativa"]) if r.get("ativa") is not None else True
        except ValueError as e:
            erros.append(f"{rid}: ativa {e}")
        r["classe_alvo"] = r.get("classe_alvo") or "*"
        regras.append(r)
    if erros:
        raise ConfiguracaoInvalida(erros)
    return regras


def _validar_condicao(cond, parametros: dict, onde: str) -> list[str]:
    if not isinstance(cond, dict):
        return [f"{onde}: condição deve ser objeto"]
    if "todas" in cond or "alguma" in cond:
        lista = cond.get("todas", cond.get("alguma"))
        if not isinstance(lista, list):
            return [f"{onde}: todas/alguma exige lista"]
        return [e for sub in lista for e in _validar_condicao(sub, parametros, onde)]
    if "nao" in cond:
        return _validar_condicao(cond["nao"], parametros, onde)
    erros = []
    if "campo" not in cond or "op" not in cond:
        return [f"{onde}: item sem campo/op: {cond}"]
    op = cond["op"]
    if op not in OPERADORES:
        erros.append(f"{onde}: operador desconhecido {op}")
    if "param" in cond and cond["param"] not in parametros:
        erros.append(f"{onde}: parâmetro inexistente {cond['param']}")
    if op not in ("is_null", "not_null") and "param" not in cond and "valor" not in cond:
        erros.append(f"{onde}: item sem valor nem param: {cond}")
    if op in _OPS_LISTA:
        esperado = parametros.get(cond["param"]) if "param" in cond else cond.get("valor")
        if ("param" not in cond or cond["param"] in parametros) and not isinstance(esperado, list):
            erros.append(f"{onde}: operador {op} exige lista em {cond.get('param', 'valor')}")
    return erros


def _validar_parametros_do_motor(parametros: dict) -> list[str]:
    erros = [f"parâmetro obrigatório ausente: {p}" for p in PARAMETROS_DO_MOTOR if p not in parametros]
    tabela = parametros.get("tabela_ir_regressiva")
    if "tabela_ir_regressiva" in parametros:
        faixas_ok = isinstance(tabela, list) and tabela and all(
            isinstance(f, dict) and "ate_dias" in f and isinstance(f.get("aliquota"), (int, float))
            for f in tabela)
        if not faixas_ok:
            erros.append("tabela_ir_regressiva: lista de {ate_dias, aliquota} esperada")
        elif sum(f["ate_dias"] is None for f in tabela) != 1:
            erros.append("tabela_ir_regressiva: precisa de exatamente uma faixa final (ate_dias nulo)")
    dias = parametros.get("dias_por_ano")
    if "dias_por_ano" in parametros and (not isinstance(dias, int) or dias <= 0):
        erros.append("dias_por_ano: inteiro positivo esperado")
    aliq = parametros.get("aliquota_ir_padrao_sem_vencimento")
    if "aliquota_ir_padrao_sem_vencimento" in parametros and (
            not isinstance(aliq, (int, float)) or not 0 <= aliq < 1):
        erros.append("aliquota_ir_padrao_sem_vencimento: fração entre 0 e 1 esperada")
    return erros


def validar(regras: list[dict], parametros: dict) -> list[str]:
    """Lista de erros de configuração (vazia = tudo certo)."""
    erros, ids = [], set()
    for r in regras:
        rid = r.get("regra_id") or "<sem id>"
        if rid in ids:
            erros.append(f"{rid}: regra_id duplicado")
        ids.add(rid)
        for campo in ("secao", "nome", "efeito", "mensagem"):
            if not r.get(campo):
                erros.append(f"{rid}: campo obrigatório vazio: {campo}")
        if r.get("efeito") not in EFEITOS:
            erros.append(f"{rid}: efeito inválido {r.get('efeito')}")
        if r.get("efeito") == "nao_recomenda" and not r.get("alternativa"):
            erros.append(f"{rid}: regra nao_recomenda sem alternativa")
        if not isinstance(r.get("prioridade"), int):
            erros.append(f"{rid}: prioridade não é inteiro")
        erros += _validar_condicao(r.get("condicao"), parametros, rid)
    return erros


def carregar(linhas_regras: list[dict], linhas_parametros: list[dict]) -> tuple[list[dict], dict]:
    """Converte e valida regras e parâmetros. Levanta ConfiguracaoInvalida com todos os erros."""
    parametros = parametros_de_linhas(linhas_parametros)
    regras = regras_de_linhas(linhas_regras)
    erros = _validar_parametros_do_motor(parametros) + validar(regras, parametros)
    if erros:
        raise ConfiguracaoInvalida(erros)
    return regras, parametros
