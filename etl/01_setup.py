# Databricks notebook source
# MAGIC %md
# MAGIC # 01 · Setup
# MAGIC Cria catálogo, schemas e `gold.dq_checks` se não existirem. Idempotente.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo (este notebook está em <raiz>/etl)

from etl.lib.esquemas import CATALOGO  # noqa: E402
from etl.lib.spark_io import criar_dq_checks  # noqa: E402

# COMMAND ----------

spark.sql(f"CREATE CATALOG IF NOT EXISTS {CATALOGO}")
for schema in ("bronze", "silver", "gold"):
    spark.sql(f"CREATE SCHEMA IF NOT EXISTS {CATALOGO}.{schema}")
criar_dq_checks(spark)
display(spark.sql(f"SHOW SCHEMAS IN {CATALOGO}"))
