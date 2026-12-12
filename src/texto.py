"""Normalização de texto compartilhada pelo ETL (nome_busca) e pela busca do app. Puro."""
from __future__ import annotations

import re
import unicodedata


def normalizar(texto) -> str:
    """Maiúsculas, sem acento, só letras e números separados por um espaço. None vira ''."""
    if not isinstance(texto, str):
        return ""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Z0-9]+", " ", sem_acento.upper()).strip()


def termos(texto, expansoes: dict[str, str]) -> list[str]:
    """Termos de busca: normaliza, troca abreviações por extenso e tira termos genéricos.

    `expansoes` vem de gold.ref_termos_busca: termo -> texto equivalente; vazio = termo genérico, descartado.
    Sem repetição, na ordem em que aparecem."""
    saida: dict[str, None] = {}
    for t in normalizar(texto).split():
        for novo in (expansoes.get(t, t) or "").split():
            saida[novo] = None
    return list(saida)
