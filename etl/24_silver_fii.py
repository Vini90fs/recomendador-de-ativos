# Databricks notebook source
# MAGIC %md
# MAGIC # 24 · Silver · FII
# MAGIC Todos os fundos listados na B3, ligados por CNPJ ao último informe da CVM: composição do ativo, imóveis e linhas
# MAGIC de inquilino. Só fatos: os cortes ficam na `40_gold_fii`. Fundo sem informe continua na tabela, sem dados.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from datetime import date  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.fii import TABELAS, de_bronze, silver_fii  # noqa: E402
from etl.lib.spark_io import gravar, ler, registrar_dq  # noqa: E402

# COMMAND ----------

informes = {t: de_bronze(t, ler(spark, f"bronze.cvm_fii_{t}")) for t in TABELAS}
silver = silver_fii(ler(spark, "bronze.b3_fundos_listados"), informes, date.today())
registrar_dq(spark, dq.checar_silver_fii(silver, date.today()))

fii, imoveis, inquilinos = silver["fii"], silver["imoveis"], silver["inquilinos"]
gravar(spark, fii, "silver.fii")
gravar(spark, imoveis, "silver.fii_imoveis")
gravar(spark, inquilinos, "silver.fii_inquilinos")
