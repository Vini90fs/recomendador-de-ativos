"""Entrada do app. Tudo passa pelo try: nem uma falha ao carregar o código vira erro do Python na tela."""
import logging
import sys
from pathlib import Path

import streamlit as st

RAIZ = str(Path(__file__).resolve().parents[1])
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("databricks").setLevel(logging.WARNING)

st.set_page_config(page_title="Recomendador de Ativos", page_icon="📊", layout="centered")
st.title("Recomendador de Ativos")
try:
    from app import tela

    tela.mostrar()
except Exception:
    logging.getLogger("app").exception("Falha ao montar a tela")
    st.error("O app não conseguiu abrir agora. Tente recarregar a página em instantes.")
