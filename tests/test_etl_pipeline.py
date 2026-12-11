"""O Job versionado e o 00_run_all rodam as mesmas etapas, e todo notebook de etapa existe."""
import re
from pathlib import Path

from etl.lib.esquemas import ESQUEMAS
from etl.lib.pipeline import ETAPAS

RAIZ = Path(__file__).resolve().parents[1]


def _notebooks_do_job() -> list[str]:
    texto = (RAIZ / "resources" / "job_etl.yml").read_text(encoding="utf-8")
    return re.findall(r"notebook_path:\s*\.\./etl/(\S+)\.py", texto)


def test_job_e_run_all_tem_as_mesmas_etapas():
    assert sorted(_notebooks_do_job()) == sorted(ETAPAS)


def test_notebooks_das_etapas_existem_e_sao_notebooks():
    for etapa in ETAPAS + ["00_run_all"]:
        arq = RAIZ / "etl" / f"{etapa}.py"
        assert arq.is_file(), etapa
        assert arq.read_text(encoding="utf-8").startswith("# Databricks notebook source"), etapa


def test_etapas_em_ordem_de_camada():
    assert ETAPAS == sorted(ETAPAS)


def test_toda_tabela_gravada_tem_esquema():
    gravadas = set()
    for etapa in ETAPAS:
        texto = (RAIZ / "etl" / f"{etapa}.py").read_text(encoding="utf-8")
        gravadas |= set(re.findall(r'gravar\(spark, \w+, "([\w.]+)"\)', texto))
    assert gravadas and gravadas <= set(ESQUEMAS)


def test_sync_do_bundle_exclui_arquivos_locais():
    texto = (RAIZ / "databricks.yml").read_text(encoding="utf-8")
    for item in [".env", ".venv", "PROMPTS_FASES.md", "desafio-tecnico-recomendador-de-ativos.md",
                 "docs/PROGRESSO.md", ".claude", "__pycache__", ".pytest_cache"]:
        assert item in texto, item
