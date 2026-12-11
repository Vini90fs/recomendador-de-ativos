# Databricks notebook source
# MAGIC %md
# MAGIC # 39 · Gold · regras e parâmetros
# MAGIC Lê `etl/seeds/regras.csv` e `etl/seeds/parametros.csv` (fonte de verdade, decisoes.md D15), valida com
# MAGIC `src.engine.carregar()` (o mesmo caminho do app) e regrava `gold.regras` e `gold.parametros`.
# MAGIC Configuração inválida: `ConfiguracaoInvalida` antes de gravar qualquer coisa.

# COMMAND ----------

import os
import sys

RAIZ = os.path.dirname(os.getcwd())
sys.path.insert(0, RAIZ)  # raiz do repo

import csv  # noqa: E402

import pandas as pd  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.spark_io import gravar, registrar_dq  # noqa: E402
from src.engine import carregar  # noqa: E402


def ler_csv(nome: str) -> list[dict]:
    with open(os.path.join(RAIZ, "etl", "seeds", nome), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# COMMAND ----------

linhas_regras, linhas_parametros = ler_csv("regras.csv"), ler_csv("parametros.csv")
regras, parametros = carregar(linhas_regras, linhas_parametros)  # levanta ConfiguracaoInvalida
print(f"válido: {len(regras)} regras, {len(parametros)} parâmetros")

# Grava o texto do CSV (a tabela é o que o app lê e converte com carregar); só prioridade e ativa tipadas.
df_regras = pd.DataFrame(linhas_regras)
df_regras["prioridade"] = df_regras["prioridade"].astype(int)
df_regras["ativa"] = df_regras["ativa"].str.strip().str.lower().map({"true": True, "false": False})
df_param = pd.DataFrame(linhas_parametros)

registrar_dq(spark, [
    dq.contagem("gold.regras", df_regras), dq.duplicidade("gold.regras", df_regras, ["regra_id"], dq.FALHA),
    dq.contagem("gold.parametros", df_param), dq.duplicidade("gold.parametros", df_param, ["chave"], dq.FALHA),
    dq.linha("gold.regras", "valida_no_motor", dq.OK, "carregar() sem erros", len(regras)),
])
gravar(spark, df_regras, "gold.regras")
gravar(spark, df_param, "gold.parametros")
