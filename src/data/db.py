"""Acesso ao Databricks via SQL Warehouse. Única camada do projeto que executa SQL."""
from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from typing import Any

import pandas as pd
from databricks import sql
from databricks.sdk.core import Config, oauth_service_principal
from dotenv import load_dotenv

load_dotenv()
log = logging.getLogger(__name__)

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


class FalhaNaBase(RuntimeError):
    """O Databricks não respondeu ou recusou o comando. Nunca significa "não encontrei dados"."""


class Sessao:
    """Uma conexão aberta, para as várias consultas de uma mesma análise."""

    def __init__(self, conexao):
        self._conexao = conexao

    def query(self, statement: str, params: dict[str, Any] | None = None) -> pd.DataFrame:
        """Executa um SELECT parametrizado (marcadores :nome) e devolve um DataFrame."""
        try:
            with self._conexao.cursor() as cur:
                cur.execute(statement, params or {})
                rows = cur.fetchall()
                cols = [c[0] for c in cur.description] if cur.description else []
        except Exception as e:
            raise FalhaNaBase("consulta recusada ou interrompida") from e
        return pd.DataFrame([tuple(r) for r in rows], columns=cols)

    def execute(self, statement: str, params: dict[str, Any] | None = None) -> None:
        """Executa um comando sem retorno (DDL/DML)."""
        try:
            with self._conexao.cursor() as cur:
                cur.execute(statement, params or {})
        except Exception as e:
            raise FalhaNaBase("comando recusado ou interrompido") from e


@contextmanager
def conexao():
    """Abre uma conexão e entrega uma Sessao. Abrir custa cerca de 2 s: use uma por análise, não uma por consulta."""
    try:
        aberta = sql.connect(**_config())
    except Exception as e:
        raise FalhaNaBase("sem conexão com o Databricks") from e
    try:
        yield Sessao(aberta)
    finally:
        try:
            aberta.close()
        except Exception:  # a resposta já está pronta: erro ao fechar não pode derrubá-la
            log.warning("Falha ao fechar a conexão", exc_info=True)


def query(statement: str, params: dict[str, Any] | None = None) -> pd.DataFrame:
    """Uma consulta avulsa, com conexão própria."""
    with conexao() as s:
        return s.query(statement, params)


def execute(statement: str, params: dict[str, Any] | None = None) -> None:
    """Um comando avulso, com conexão própria."""
    with conexao() as s:
        s.execute(statement, params)
