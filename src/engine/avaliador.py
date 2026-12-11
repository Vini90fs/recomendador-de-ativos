"""Motor de regras: aplica as regras (dados) às características de um ativo.

Puro, sem I/O. Não conhece nenhum ativo pelo nome: só lê campos do dict de
características e compara com valores ou parâmetros que vêm de gold.regras e
gold.parametros. Contrato completo na seção 5 do CLAUDE.md.
"""
from __future__ import annotations

import string

from .derivados import derivar
from .entrada import sanear

EFEITOS = ("recomenda", "recomenda_com_condicao", "nao_recomenda")
SEM_REGRA = "sem_regra_aplicavel"
_GRAVIDADE = {efeito: i for i, efeito in enumerate(EFEITOS)}
OPERADORES = ("eq", "ne", "in", "nin", "gt", "gte", "lt", "lte", "is_null", "not_null")
_NAO_INFORMADO = "não informado"


class RegraInvalida(ValueError):
    """Regra ou parâmetro mal formado (erro de configuração, não do ativo)."""


# --------------------------------------------------------------------------- condição

def _norm(v):
    """Strings comparadas sem diferenciar caixa e espaços nas pontas."""
    if isinstance(v, str):
        return v.strip().casefold()
    if isinstance(v, (list, tuple, set)):
        return [_norm(x) for x in v]
    return v


def _valor_esperado(item: dict, parametros: dict):
    if "param" in item:
        chave = item["param"]
        if chave not in parametros:
            raise RegraInvalida(f"parâmetro inexistente: {chave}")
        return parametros[chave]
    return item.get("valor")


def _comparar(op: str, atual, esperado) -> bool:
    if op == "is_null":
        return atual is None
    if op == "not_null":
        return atual is not None
    if atual is None:
        return False  # campo ausente nunca satisfaz uma comparação
    a, e = _norm(atual), _norm(esperado)
    try:
        if op == "eq":
            return a == e
        if op == "ne":
            return a != e
        if op in ("in", "nin"):
            if not isinstance(e, list):
                raise RegraInvalida(f"operador {op} exige lista, recebeu {esperado!r}")
            return (a in e) if op == "in" else (a not in e)
        if op == "gt":
            return a > e
        if op == "gte":
            return a >= e
        if op == "lt":
            return a < e
        if op == "lte":
            return a <= e
    except TypeError:
        return False  # tipos incomparáveis (ex.: texto x número): não satisfaz
    raise RegraInvalida(f"operador desconhecido: {op}")


def avaliar_condicao(cond: dict, caracteristicas: dict, parametros: dict) -> bool:
    """Avalia {"todas": [...]}, {"alguma": [...]}, {"nao": {...}} ou um item simples."""
    if not isinstance(cond, dict):
        raise RegraInvalida(f"condição deve ser objeto JSON: {cond!r}")
    if "todas" in cond:
        return all(avaliar_condicao(c, caracteristicas, parametros) for c in cond["todas"])
    if "alguma" in cond:
        return any(avaliar_condicao(c, caracteristicas, parametros) for c in cond["alguma"])
    if "nao" in cond:
        return not avaliar_condicao(cond["nao"], caracteristicas, parametros)
    if "campo" in cond and "op" in cond:
        esperado = _valor_esperado(cond, parametros)
        return _comparar(cond["op"], caracteristicas.get(cond["campo"]), esperado)
    raise RegraInvalida(f"condição mal formada: {cond!r}")


# --------------------------------------------------------------------------- texto

class _Formatador(string.Formatter):
    """Preenche {campo} e {param} sem nunca quebrar: ausente/None vira 'não informado'."""

    def get_value(self, key, args, kwargs):
        return kwargs.get(key)

    def format_field(self, value, format_spec):
        if value is None:
            return _NAO_INFORMADO
        if isinstance(value, bool):
            return "sim" if value else "não"
        if isinstance(value, (list, tuple)):
            return ", ".join(str(v) for v in value)
        try:
            texto = format(value, format_spec)
        except (ValueError, TypeError):
            texto = str(value)
        return texto.replace(".", ",") if isinstance(value, float) else texto


def preencher(texto: str | None, caracteristicas: dict, parametros: dict) -> str | None:
    if not texto:
        return None
    contexto = {**parametros, **caracteristicas}
    try:
        return _Formatador().vformat(texto, (), contexto)
    except (ValueError, IndexError, KeyError, AttributeError):
        return texto  # texto com chaves malformadas: mostra como está


# --------------------------------------------------------------------------- motor

def _aplica_a_classe(regra: dict, classe) -> bool:
    alvo = regra.get("classe_alvo") or "*"
    return alvo == "*" or _norm(alvo) == _norm(classe)


def regras_disparadas(caracteristicas: dict, regras: list[dict], parametros: dict) -> list[dict]:
    """Regras ativas cuja classe e condição casam, ordenadas por gravidade e prioridade."""
    disparadas = []
    for regra in regras:
        if not regra.get("ativa", True):
            continue
        if not _aplica_a_classe(regra, caracteristicas.get("classe")):
            continue
        if avaliar_condicao(regra["condicao"], caracteristicas, parametros):
            disparadas.append(regra)
    return sorted(disparadas, key=lambda r: (-_GRAVIDADE[r["efeito"]], r["prioridade"], r["regra_id"]))


def avaliar(caracteristicas: dict, regras: list[dict], parametros: dict, ano_referencia: int) -> dict:
    """Aplica as regras e devolve o veredito.

    Retorno:
      veredito: recomenda | recomenda_com_condicao | nao_recomenda | sem_regra_aplicavel
      objetivo: objetivo da regra de menor prioridade entre as do efeito vencedor que
                têm objetivo (None se não recomenda ou se nenhuma tem)
      regras_disparadas: [{regra_id, secao, nome, efeito, mensagem, alternativa}]
      alternativa: alternativa da primeira regra nao_recomenda que tem uma (senão None)
      caracteristicas: as características avaliadas, com os campos derivados
      campos_ignorados: campos recebidos com tipo errado ou ilegíveis, tratados como ausentes
    """
    saneadas, ignorados = sanear(caracteristicas)
    c = derivar(saneadas, parametros, ano_referencia)
    disparadas = regras_disparadas(c, regras, parametros)

    if not disparadas:
        return {"veredito": SEM_REGRA, "objetivo": None, "regras_disparadas": [],
                "alternativa": None, "caracteristicas": c, "campos_ignorados": ignorados}

    veredito = disparadas[0]["efeito"]  # já ordenadas pela gravidade
    objetivo = None
    alternativa = None
    if veredito == "nao_recomenda":
        alternativa = next((r["alternativa"] for r in disparadas
                            if r["efeito"] == "nao_recomenda" and r.get("alternativa")), None)
    else:
        candidatas = sorted((r for r in disparadas if r.get("objetivo")),
                            key=lambda r: (r["efeito"] != veredito, r["prioridade"]))
        objetivo = candidatas[0]["objetivo"] if candidatas else None

    return {
        "veredito": veredito,
        "objetivo": objetivo,
        "regras_disparadas": [
            {
                "regra_id": r["regra_id"],
                "secao": r["secao"],
                "nome": r["nome"],
                "efeito": r["efeito"],
                "mensagem": preencher(r.get("mensagem"), c, parametros),
                "alternativa": preencher(r.get("alternativa"), c, parametros),
            }
            for r in disparadas
        ],
        "alternativa": preencher(alternativa, c, parametros),
        "caracteristicas": c,
        "campos_ignorados": ignorados,
    }
