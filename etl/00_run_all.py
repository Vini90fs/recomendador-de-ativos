# Databricks notebook source
# MAGIC %md
# MAGIC # 00 · Reconstrói tudo do zero
# MAGIC Roda as etapas de `etl/lib/pipeline.py` em ordem. Cada etapa regrava as tabelas inteiras
# MAGIC (idempotente). A primeira etapa que falhar interrompe o restante e este notebook termina em erro.
# MAGIC O Job (`resources/job_etl.yml`) roda as mesmas etapas como tarefas.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from etl.lib.pipeline import DATA_INICIO_PADRAO, ETAPAS  # noqa: E402

dbutils.widgets.text("data_inicio", DATA_INICIO_PADRAO)
PARAMETROS = {"data_inicio": dbutils.widgets.get("data_inicio")}
TIMEOUT_S = 1800

# COMMAND ----------

import time  # noqa: E402

for etapa in ETAPAS:
    t0 = time.time()
    print(f">> {etapa}", flush=True)
    dbutils.notebook.run(f"./{etapa}", TIMEOUT_S, PARAMETROS)  # exceção da etapa interrompe o laço
    print(f"   ok em {time.time() - t0:.0f} s", flush=True)

display(spark.sql("SELECT * FROM arko.gold.dq_checks ORDER BY resultado DESC, tabela, checagem"))
