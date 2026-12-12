# Databricks notebook source
# MAGIC %md
# MAGIC # 22 · Silver · fundos
# MAGIC - `silver.fundos_cadastro`: universo tipado, com classe, FIC, público-alvo, prazo de resgate, gestor e administrador.
# MAGIC   O padrão de texto que marca fundo DI vem de `etl/seeds/parametros.csv` (decisoes.md D23).
# MAGIC - `silver.fundos_informe`: cota, patrimônio e cotistas por dia, um mês por vez.

# COMMAND ----------

import os
import sys

RAIZ = os.path.dirname(os.getcwd())
sys.path.insert(0, RAIZ)  # raiz do repo

import csv  # noqa: E402
from datetime import date  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.esquemas import nome_completo  # noqa: E402
from etl.lib.fundos import ler_ref_termos, silver_fundos, silver_informe  # noqa: E402
from etl.lib.spark_io import gravar, gravar_lotes, ler, registrar_dq  # noqa: E402
from src.engine import parametros_de_linhas  # noqa: E402

with open(os.path.join(RAIZ, "etl", "seeds", "parametros.csv"), encoding="utf-8", newline="") as f:
    PARAMETROS = parametros_de_linhas(list(csv.DictReader(f)))
REF_TERMOS = ler_ref_termos(os.path.join(RAIZ, "etl", "seeds", "ref_termos_busca.csv"))

# COMMAND ----------

registro = {n: ler(spark, f"bronze.cvm_{n}") for n in ("registro_fundo", "registro_classe", "registro_subclasse")}
cadastro = silver_fundos(registro, ler(spark, "bronze.cvm_extrato"), PARAMETROS,
                         dict(zip(REF_TERMOS["termo"], REF_TERMOS["expansao"])))
registrar_dq(spark, dq.checar_fundos_cadastro(cadastro))
gravar(spark, cadastro, "silver.fundos_cadastro")

# COMMAND ----------

BRONZE = nome_completo("bronze.cvm_informe_diario")
meses = [r["mes"] for r in spark.sql(f"SELECT DISTINCT mes FROM {BRONZE} ORDER BY mes").collect()]
estatisticas = {}


def lotes():
    for mes in meses:
        df = silver_informe(spark.sql(f"SELECT * FROM {BRONZE} WHERE mes = '{mes}'").toPandas())
        estatisticas[mes] = dq.estatisticas_informe(df)
        yield df


gravar_lotes(spark, lotes(), "silver.fundos_informe",
             conferir=lambda: registrar_dq(spark, dq.checar_informe(estatisticas, date.today())))
