"""Fase 0: app mínimo que lê uma tabela de teste do Databricks em tempo de execução."""
import logging
import sys
from pathlib import Path

import streamlit as st

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

st.set_page_config(page_title="Recomendador de Ativos", layout="centered")
st.title("Recomendador de Ativos")
st.caption("Fase 0: teste de leitura do Databricks via SQL Warehouse")

try:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.data.db import query

    with st.spinner("Consultando o Databricks (o warehouse pode levar alguns segundos para ligar)..."):
        df = query("SELECT id, descricao, criado_em FROM arko.bronze._smoke ORDER BY id")
    st.success(f"{len(df)} linhas lidas de arko.bronze._smoke")
    st.dataframe(df, hide_index=True)
except Exception:
    # Detalhe técnico só no log do servidor; a tela nunca mostra stack trace.
    log.exception("Falha ao carregar dados do Databricks")
    st.error("Não foi possível consultar o Databricks agora. Tente novamente em instantes.")
