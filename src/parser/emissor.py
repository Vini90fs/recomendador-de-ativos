"""Nome de banco digitado -> linha de gold.ref_emissores. Puro.

Só aceita sem perguntar quando o nome digitado é igual a um apelido ou nome do cadastro. Nome parcial, com palavra
a mais ou com erro de digitação vira lista para o usuário escolher (decisoes.md D47)."""
from __future__ import annotations

from src.parser.busca_fundo import _um_erro
from src.parser.vocabulario import INSTITUICAO_GENERICA
from src.texto import normalizar

LIMITE = 8
TAMANHO_MIN_ERRO = 5
GENERICOS = frozenset("BANCO BCO S A SA LTDA DE DO DA DOS DAS E".split())


def _nucleo(nome: str) -> frozenset[str]:
    return frozenset(normalizar(nome).split()) - GENERICOS


def _distintivas(nome: str) -> list[str]:
    """Palavras que dizem qual é a instituição, na ordem em que aparecem."""
    return [p for p in normalizar(nome).split() if p not in INSTITUICAO_GENERICA]


def procurar(nome: str, emissores: list[dict]) -> dict:
    """{'emissor': linha | None, 'candidatos': [linhas], 'total': n}. Sem emissor nem candidato: não está na base."""
    texto = normalizar(nome)
    nada = {"emissor": None, "candidatos": [], "total": 0}
    if not texto:
        return nada
    digitado = _nucleo(nome)
    nomes = [(e, [a for a in (e.get("aliases") or "").split("|") if a], e.get("nome_busca") or "") for e in emissores]

    exatos = [e for e, apelidos, busca in nomes if texto in apelidos or texto == busca]
    if not exatos and digitado:
        exatos = [e for e, apelidos, busca in nomes if digitado in [_nucleo(n) for n in (*apelidos, busca)]]
    if len(exatos) == 1:
        return {"emissor": exatos[0], "candidatos": [], "total": 1}
    if exatos:
        return {"emissor": None, "candidatos": exatos[:LIMITE], "total": len(exatos)}
    distintivas = frozenset(_distintivas(nome))
    if not distintivas:  # só palavras genéricas: qualquer semelhança seria com o tipo da instituição
        return nada

    def parecido(e, apelidos, busca):
        nucleos = [n for n in map(_nucleo, (*apelidos, busca)) if n]
        # Parte do nome: só vale se ele começa pela palavra digitada ("Horizonte" não é a cooperativa de Belo
        # Horizonte), ou se a instituição tem apelido, isto é, é emissora conhecida.
        proprias = _distintivas(busca)
        if any(digitado < n for n in nucleos) and (apelidos or (proprias and proprias[0] in distintivas)):
            return 0
        if any(_distintivas(a) and _nucleo(a) < digitado for a in apelidos):
            return 0
        if any(len(n) == len(digitado) and all(
                any(d == t or (min(len(d), len(t)) >= TAMANHO_MIN_ERRO and _um_erro(d, t)) for t in n)
                for d in digitado) for n in nucleos):
            return 1
        return None

    achados = [(p, not apelidos, e) for e, apelidos, busca in nomes if (p := parecido(e, apelidos, busca)) is not None]
    achados.sort(key=lambda a: (a[0], a[1], a[2]["nome"]))  # com apelido primeiro: são os emissores mais conhecidos
    return {"emissor": None, "candidatos": [e for *_, e in achados][:LIMITE], "total": len(achados)}
