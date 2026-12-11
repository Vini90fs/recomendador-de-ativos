"""Fixtures: carregam os seeds reais (etl/seeds) que viram gold.regras e gold.parametros."""
import csv
from pathlib import Path

import pytest

from src.engine import parametros_de_linhas, regras_de_linhas

SEEDS = Path(__file__).resolve().parents[1] / "etl" / "seeds"
ANO_REFERENCIA = 2026


def _ler_csv(nome: str) -> list[dict]:
    with open(SEEDS / nome, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@pytest.fixture
def linhas_parametros() -> list[dict]:
    return _ler_csv("parametros.csv")


@pytest.fixture
def regras() -> list[dict]:
    return regras_de_linhas(_ler_csv("regras.csv"))


@pytest.fixture
def parametros(linhas_parametros) -> dict:
    return parametros_de_linhas(linhas_parametros)
