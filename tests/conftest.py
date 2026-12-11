"""Fixtures: carregam os seeds reais (etl/seeds) que viram gold.regras e gold.parametros,
pelo mesmo caminho de produção: carregar() converte e valida."""
import csv
from pathlib import Path

import pytest

from src.engine import carregar

SEEDS = Path(__file__).resolve().parents[1] / "etl" / "seeds"
ANO_REFERENCIA = 2026


def _ler_csv(nome: str) -> list[dict]:
    with open(SEEDS / nome, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def linhas_regras() -> list[dict]:
    return _ler_csv("regras.csv")


@pytest.fixture
def linhas_parametros() -> list[dict]:
    return _ler_csv("parametros.csv")


@pytest.fixture
def configuracao(linhas_regras, linhas_parametros) -> tuple[list[dict], dict]:
    return carregar(linhas_regras, linhas_parametros)


@pytest.fixture
def regras(configuracao) -> list[dict]:
    return configuracao[0]


@pytest.fixture
def parametros(configuracao) -> dict:
    return configuracao[1]
