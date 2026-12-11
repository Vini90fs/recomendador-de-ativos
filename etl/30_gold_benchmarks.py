# Databricks notebook source
# MAGIC %md
# MAGIC # 30 · Gold · benchmarks
# MAGIC `gold.benchmarks` (índice acumulado desde `data_inicio`, para o gráfico) e
# MAGIC `gold.benchmark_rentabilidade` (12/24/36 meses). FALHA nas checagens: nada é gravado.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from datetime import date  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.pipeline import DATA_INICIO_PADRAO  # noqa: E402
from etl.lib.spark_io import gravar, ler, registrar_dq  # noqa: E402
from etl.lib.transforma import gold_benchmark_rentabilidade, gold_benchmarks  # noqa: E402

dbutils.widgets.text("data_inicio", DATA_INICIO_PADRAO)
DATA_INICIO = date.fromisoformat(dbutils.widgets.get("data_inicio"))

# COMMAND ----------

benchmarks = gold_benchmarks(ler(spark, "silver.indicadores"), DATA_INICIO)
rentab = gold_benchmark_rentabilidade(benchmarks)
registrar_dq(spark, dq.checar_benchmarks(benchmarks)
             + dq.checar_rentabilidade(rentab, ["benchmark", "janela_meses"], "gold.benchmark_rentabilidade"))
gravar(spark, benchmarks, "gold.benchmarks")
gravar(spark, rentab, "gold.benchmark_rentabilidade")
display(rentab)
