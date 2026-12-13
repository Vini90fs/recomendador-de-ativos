"""Acesso ao Databricks via SQL Warehouse. Única camada do projeto que executa SQL."""
from __future__ import annotations

import os
from typing import Any

import pandas as pd
from databricks import sql
from databricks.sdk.core import Config, oauth_service_principal
from dotenv import load_dotenv

load_dotenv()

_ENDERECO = ("DATABRICKS_SERVER_HOSTNAME", "DATABRICKS_HTTP_PATH")
_APP = ("DATABRICKS_CLIENT_ID", "DATABRICKS_CLIENT_SECRET")
_TOKEN = "DATABRICKS_TOKEN"


def _config() -> dict[str, Any]:
    """Com DATABRICKS_CLIENT_ID e _SECRET, entra como o service principal do app; sem eles, com o token do .env."""
    do_app = any(os.getenv(k) for k in _APP)
    faltam = [k for k in (*_ENDERECO, *(_APP if do_app else (_TOKEN,))) if not os.getenv(k)]
    if faltam:
        raise RuntimeError(f"Variáveis ausentes no ambiente: {', '.join(faltam)}")
    host = os.environ["DATABRICKS_SERVER_HOSTNAME"].removeprefix("https://").rstrip("/")
    config: dict[str, Any] = {"server_hostname": host, "http_path": os.environ["DATABRICKS_HTTP_PATH"]}
    if not do_app:
        return {**config, "access_token": os.environ[_TOKEN]}

    def credencial():
        # auth_type explícito: sem ele, o SDK recusa quando também há DATABRICKS_TOKEN no ambiente.
        return oauth_service_principal(Config(
            host=f"https://{host}", client_id=os.environ[_APP[0]], client_secret=os.environ[_APP[1]],
            auth_type="oauth-m2m", scopes=["sql"]))

    return {**config, "credentials_provider": credencial}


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
