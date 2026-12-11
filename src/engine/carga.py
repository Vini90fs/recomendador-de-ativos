"""Converte linhas de gold.regras / gold.parametros (ou dos seeds CSV) em dados do motor.

Puro: recebe linhas já lidas (dicts de strings ou valores nativos) e devolve
estruturas tipadas. Quem lê do Databricks ou do CSV é outra camada.
"""
from __future__ import annotations

import json

from .avaliador import EFEITOS, OPERADORES, RegraInvalida

TIPOS_PARAMETRO = ("int", "float", "str", "bool", "json")
_VERDADEIROS = {"true", "1", "sim", "yes"}


def _vazio_para_none(v):
    return None if v is None or (isinstance(v, str) and v.strip() == "") else v


def _bool(v) -> bool:
    return v if isinstance(v, bool) else str(v).strip().lower() in _VERDADEIROS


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
    """[{chave, valor, tipo, descricao}] -> {chave: valor tipado}."""
    parametros = {}
    for linha in linhas:
        chave = linha["chave"]
        if chave in parametros:
            raise RegraInvalida(f"parâmetro duplicado: {chave}")
        parametros[chave] = converter_parametro(linha["valor"], linha["tipo"])
    return parametros


def regras_de_linhas(linhas: list[dict]) -> list[dict]:
    """Linhas de gold.regras -> regras com condicao em dict, prioridade int e ativa bool."""
    regras = []
    for linha in linhas:
        r = {k: _vazio_para_none(v) for k, v in linha.items()}
        cond = r["condicao"]
        try:
            r["condicao"] = json.loads(cond) if isinstance(cond, str) else cond
        except json.JSONDecodeError as e:
            raise RegraInvalida(f"{r['regra_id']}: condicao não é JSON válido ({e})") from e
        r["prioridade"] = int(r["prioridade"])
        r["ativa"] = _bool(r["ativa"]) if r.get("ativa") is not None else True
        r["classe_alvo"] = r.get("classe_alvo") or "*"
        regras.append(r)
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
    if cond["op"] not in OPERADORES:
        erros.append(f"{onde}: operador desconhecido {cond['op']}")
    if "param" in cond and cond["param"] not in parametros:
        erros.append(f"{onde}: parâmetro inexistente {cond['param']}")
    if cond["op"] not in ("is_null", "not_null") and "param" not in cond and "valor" not in cond:
        erros.append(f"{onde}: item sem valor nem param: {cond}")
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
        erros += _validar_condicao(r.get("condicao"), parametros, rid)
    return erros
