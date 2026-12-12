# Databricks notebook source
# MAGIC %md
# MAGIC # 23 · Silver · emissores
# MAGIC Instituições ativas com o segmento prudencial do BCB (S1 a S5). Sem segmento no BCB: nulo, nunca estimado.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from datetime import date  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.emissores import silver_emissores  # noqa: E402
from etl.lib.spark_io import gravar, ler, registrar_dq  # noqa: E402

# COMMAND ----------

emissores = silver_emissores(ler(spark, "bronze.bcb_instituicoes"))
registrar_dq(spark, dq.checar_emissores(emissores, date.today()))
gravar(spark, emissores, "silver.emissores")
