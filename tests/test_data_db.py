"""src.data.db: qual credencial é usada. Valores fictícios, sem conexão."""
import pytest

from src.data import db

BASE = {"DATABRICKS_SERVER_HOSTNAME": "https://exemplo.cloud.databricks.com/", "DATABRICKS_HTTP_PATH": "/sql/1.0/warehouses/x"}


@pytest.fixture
def ambiente(monkeypatch):
    for k in (*db._ENDERECO, *db._APP, db._TOKEN):
        monkeypatch.delenv(k, raising=False)

    def definir(**valores):
        for k, v in {**BASE, **valores}.items():
            monkeypatch.setenv(k, v)
    return definir


def test_so_com_token_usa_o_token(ambiente):
    ambiente(DATABRICKS_TOKEN="ficticio")
    assert db._config() == {"server_hostname": "exemplo.cloud.databricks.com",
                            "http_path": "/sql/1.0/warehouses/x", "access_token": "ficticio"}


def test_service_principal_vence_o_token(ambiente, monkeypatch):
    ambiente(DATABRICKS_TOKEN="ficticio", DATABRICKS_CLIENT_ID="id", DATABRICKS_CLIENT_SECRET="segredo")
    recebido = {}
    monkeypatch.setattr(db, "Config", lambda **k: recebido.update(k) or "config")
    monkeypatch.setattr(db, "oauth_service_principal", lambda c: c)
    config = db._config()
    assert "access_token" not in config
    assert config["credentials_provider"]() == "config"
    assert recebido == {"host": "https://exemplo.cloud.databricks.com", "client_id": "id", "client_secret": "segredo",
                        "auth_type": "oauth-m2m", "scopes": ["sql"]}


def test_credencial_incompleta_diz_so_o_nome_da_variavel(ambiente):
    ambiente(DATABRICKS_CLIENT_ID="id-ficticio")
    with pytest.raises(RuntimeError) as e:
        db._config()
    assert "DATABRICKS_CLIENT_SECRET" in str(e.value) and "id-ficticio" not in str(e.value)
