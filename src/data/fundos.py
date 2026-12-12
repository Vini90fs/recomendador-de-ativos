"""Leituras de fundos em gold, em tempo de execução, via SQL Warehouse. Sem cache."""
from __future__ import annotations

from src.data.db import query
from src.parser.busca_fundo import buscar

SQL_CATALOGO = """
SELECT fundo_id, cnpj, nome, nome_busca, classe_fundo, publico_alvo, cotistas
FROM arko.gold.fundos
"""
SQL_TERMOS = "SELECT termo, expansao FROM arko.gold.ref_termos_busca"


def buscar_fundo(texto: str) -> dict:
    """Candidatos para o que o usuário digitou (formato em src/parser/busca_fundo.py)."""
    catalogo = query(SQL_CATALOGO)
    catalogo = catalogo.astype(object).where(catalogo.notna(), None)
    ref = query(SQL_TERMOS)
    return buscar(texto, catalogo.to_dict("records"), dict(zip(ref["termo"], ref["expansao"])))
