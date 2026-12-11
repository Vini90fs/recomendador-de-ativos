# Databricks notebook source
# MAGIC %md
# MAGIC # 20 · Silver · indicadores do Banco Central
# MAGIC Tipa (data, valor como fração), remove duplicatas exatas e checa qualidade.
# MAGIC FALHA nas checagens: grava `gold.dq_checks` e levanta erro antes de gravar a silver.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from datetime import date  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.spark_io import gravar, ler, registrar_dq  # noqa: E402
from etl.lib.transforma import silver_indicadores  # noqa: E402

# COMMAND ----------

silver = silver_indicadores(ler(spark, "bronze.bcb_sgs"))
registrar_dq(spark, dq.checar_indicadores(silver, date.today()))
gravar(spark, silver, "silver.indicadores")
display(silver.groupby("indicador")["data"].agg(["min", "max", "count"]).reset_index())
