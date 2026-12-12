"""Busca de fundo por CNPJ ou nome aproximado. Puro: recebe o catálogo já lido de gold.fundos.

Só encontra candidatos; nunca participa do veredito. Havendo mais de um candidato, quem escolhe é o usuário."""
from __future__ import annotations

import math
import re
from collections import Counter

from src.texto import termos

LIMITE = 5
PONTUACAO_MINIMA = 0.6
# Quanto vale cada tipo de casamento entre o termo digitado e um termo da denominação.
EXATO, PREFIXO, ERRO_DE_DIGITACAO = 1.0, 0.9, 0.8
TAMANHO_MIN_PREFIXO, TAMANHO_MIN_ERRO = 3, 5
RE_CNPJ = re.compile(r"(?<!\d)\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}(?!\d)")


def _um_erro(a: str, b: str) -> bool:
    """True se a e b diferem por uma letra trocada, a mais, a menos ou por duas vizinhas invertidas."""
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        return a[i + 1:] == b[i + 1:] or (a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:])
    curto, longo = sorted((a, b), key=len)
    return curto[i:] == longo[i + 1:]


def _semelhanca(digitado: str, termo: str) -> float:
    if digitado == termo:
        return EXATO
    if len(digitado) >= TAMANHO_MIN_PREFIXO and termo.startswith(digitado):
        return PREFIXO
    # Só entre palavras: código com número (ex.: de negociação) não é erro de digitação de um nome.
    if (digitado.isalpha() and termo.isalpha() and min(len(digitado), len(termo)) >= TAMANHO_MIN_ERRO
            and _um_erro(digitado, termo)):
        return ERRO_DE_DIGITACAO
    return 0.0


def cnpj_digitado(texto: str) -> str | None:
    """CNPJ (14 dígitos, com ou sem pontuação) dentro do texto; senão None."""
    m = RE_CNPJ.search(texto or "")
    return re.sub(r"\D", "", m.group(0)) if m else None


def buscar(texto: str, catalogo: list[dict], expansoes: dict[str, str], limite: int = LIMITE) -> dict:
    """catalogo: dicts com pelo menos cnpj, nome_busca e cotistas.

    Devolve {por: 'cnpj' | 'nome', candidatos: [dict + pontuacao], total, unico}. `total` conta os que empatam
    na melhor pontuação; `unico` só é True quando há um só e ele casa exatamente com tudo que foi digitado."""
    cnpj = cnpj_digitado(texto)
    if cnpj:
        achados = [dict(f, pontuacao=1.0) for f in catalogo if f["cnpj"] == cnpj]
        return {"por": "cnpj", "candidatos": achados[:limite], "total": len(achados), "unico": len(achados) == 1}

    nomes = [set((f["nome_busca"] or "").split()) for f in catalogo]
    frequencia = Counter(t for nome in nomes for t in nome)
    # Termo raro pesa mais; termo que não existe na base pesa o máximo e derruba a pontuação.
    semelhantes, peso = {}, {}
    for d in termos(texto, expansoes):
        semelhantes[d] = {t: s for t in frequencia if (s := _semelhanca(d, t))}
        peso[d] = math.log(1 + len(catalogo) / (1 + sum(frequencia[t] for t in semelhantes[d])))
    total_peso = sum(peso.values())

    pontuados = []
    for f, nome in zip(catalogo, nomes):
        p = sum(peso[d] * max((s for t, s in semelhantes[d].items() if t in nome), default=0.0) for d in peso)
        if total_peso and p / total_peso >= PONTUACAO_MINIMA:
            pontuados.append(dict(f, pontuacao=round(p / total_peso, 4)))
    pontuados.sort(key=lambda f: (-f["pontuacao"], -(f.get("cotistas") or 0), f["nome_busca"]))
    melhor = pontuados[0]["pontuacao"] if pontuados else None
    total = sum(f["pontuacao"] == melhor for f in pontuados)
    return {"por": "nome", "candidatos": pontuados[:limite], "total": total, "unico": total == 1 and melhor == EXATO}
