"""Fase 0: app mínimo que lê uma tabela de teste do Databricks em tempo de execução."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import streamlit as st  # noqa: E402

from src.data.db import query  # noqa: E402

st.set_page_config(page_title="Recomendador de Ativos", layout="centered")
st.title("Recomendador de Ativos")
st.caption("Fase 0: teste de leitura do Databricks via SQL Warehouse")

try:
    with st.spinner("Consultando o Databricks (o warehouse pode levar alguns segundos para ligar)..."):
        df = query("SELECT id, descricao, criado_em FROM arko.bronze._smoke ORDER BY id")
    st.success(f"{len(df)} linhas lidas de arko.bronze._smoke")
    st.dataframe(df, hide_index=True)
except Exception:
    st.error("Não foi possível consultar o Databricks agora. Tente novamente em instantes.")
