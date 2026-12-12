# Databricks notebook source
# MAGIC %md
# MAGIC # 21 · Silver · Tesouro Direto
# MAGIC Tipa (datas, taxas como fração, PU), remove duplicatas exatas e confere que todo tipo de título está
# MAGIC mapeado em `etl/seeds/ref_tesouro_tipos.csv` (tipo novo: `raise`).

# COMMAND ----------

import os
import sys

RAIZ = os.path.dirname(os.getcwd())
sys.path.insert(0, RAIZ)  # raiz do repo

from datetime import date  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.spark_io import gravar, ler, registrar_dq  # noqa: E402
from etl.lib.transforma import ler_ref_tesouro, silver_tesouro  # noqa: E402

REF = ler_ref_tesouro(os.path.join(RAIZ, "etl", "seeds", "ref_tesouro_tipos.csv"))

# COMMAND ----------

silver = silver_tesouro(ler(spark, "bronze.tesouro_precos_taxas"), REF)
registrar_dq(spark, dq.checar_tesouro_silver(silver, date.today()))
gravar(spark, silver, "silver.tesouro_precos_taxas")
print(f"{len(silver)} linhas, data_base de {silver['data_base'].min()} a {silver['data_base'].max()}")
