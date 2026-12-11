"""Acesso ao Databricks via SQL Warehouse. Única camada do projeto que executa SQL."""
from __future__ import annotations

import os
from typing import Any

import pandas as pd
from databricks import sql
from dotenv import load_dotenv

load_dotenv()

_REQUIRED = ("DATABRICKS_SERVER_HOSTNAME", "DATABRICKS_HTTP_PATH", "DATABRICKS_TOKEN")


def _config() -> dict[str, str]:
    missing = [k for k in _REQUIRED if not os.getenv(k)]
    if missing:
        raise RuntimeError(f"Variáveis ausentes no ambiente: {', '.join(missing)}")
    return {
        "server_hostname": os.environ["DATABRICKS_SERVER_HOSTNAME"],
        "http_path": os.environ["DATABRICKS_HTTP_PATH"],
        "access_token": os.environ["DATABRICKS_TOKEN"],
    }


def query(statement: str, params: dict[str, Any] | None = None) -> pd.DataFrame:
    """Executa um SELECT parametrizado (marcadores :nome) e devolve um DataFrame."""
    with sql.connect(**_config()) as conn, conn.cursor() as cur:
        cur.execute(statement, params or {})
        rows = cur.fetchall()
        cols = [c[0] for c in cur.description] if cur.description else []
    return pd.DataFrame([tuple(r) for r in rows], columns=cols)


def execute(statement: str, params: dict[str, Any] | None = None) -> None:
    """Executa um comando sem retorno (DDL/DML)."""
    with sql.connect(**_config()) as conn, conn.cursor() as cur:
        cur.execute(statement, params or {})
