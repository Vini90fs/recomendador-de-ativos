# Databricks notebook source
# MAGIC %md
# MAGIC # 40 · Gold · FII
# MAGIC `gold.fii`: características do motor por fundo listado. Os cortes do tipo e das contagens vêm de
# MAGIC `gold.parametros` (por isso roda depois da 39): um UPDATE na tabela e esta etapa de novo mudam o resultado.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from etl.lib import dq  # noqa: E402
from etl.lib.fii import gold_fii  # noqa: E402
from etl.lib.spark_io import gravar, ler, registrar_dq  # noqa: E402
from src.engine import parametros_de_linhas  # noqa: E402

# COMMAND ----------

parametros = parametros_de_linhas(ler(spark, "gold.parametros").to_dict("records"))
silver = {nome: ler(spark, tabela) for nome, tabela in (
    ("fii", "silver.fii"), ("imoveis", "silver.fii_imoveis"), ("inquilinos", "silver.fii_inquilinos"))}
fii = gold_fii(silver, parametros)
registrar_dq(spark, dq.checar_gold_fii(fii))
gravar(spark, fii, "gold.fii")
