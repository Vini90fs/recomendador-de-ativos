"""App mínimo da Fase 6: lê gold.regras no Databricks em tempo de execução, sem cache."""
import logging
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

st.set_page_config(page_title="Recomendador de Ativos", layout="centered")
st.title("Recomendador de Ativos")
st.caption("Regras da filosofia de investimento, lidas do Databricks agora")

try:
    st.secrets.load_if_toml_exists()  # na hospedagem, leva os segredos ao ambiente; no computador, vale o .env
    from src.data import ativos

    with st.spinner("Consultando o Databricks (o warehouse pode levar cerca de 30 segundos para ligar)..."):
        regras = ativos.BaseDatabricks().regras()
    ativas = sorted((r for r in regras if r["ativa"]), key=lambda r: (r["secao"], r["prioridade"]))
    st.success(f"{len(ativas)} regras ativas na base.")
    st.dataframe([{"Seção": r["secao"], "Regra": r["nome"], "Efeito": r["efeito"]} for r in ativas], hide_index=True)
except Exception:
    log.exception("Falha ao ler gold.regras")
    st.error("Não consegui consultar a base agora. Tente de novo em instantes.")
