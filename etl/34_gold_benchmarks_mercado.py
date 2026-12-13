# Databricks notebook source
# MAGIC %md
# MAGIC # 34 · Gold · benchmarks de mercado
# MAGIC Benchmark de FII por um ETF (D41), em tabela própria: a `30_gold_benchmarks` depende do SGS e regrava a dela inteira.

# COMMAND ----------

import os
import sys

RAIZ = os.path.dirname(os.getcwd())
sys.path.insert(0, RAIZ)  # raiz do repo

from etl.lib import dq  # noqa: E402
from etl.lib.mercado import benchmarks_de_mercado, limpar_precos  # noqa: E402
from etl.lib.spark_io import gravar, ler, registrar_dq  # noqa: E402
from etl.lib.transforma import gold_benchmark_rentabilidade  # noqa: E402

# COMMAND ----------

precos = limpar_precos(ler(spark, "bronze.yahoo_precos"), ler(spark, "bronze.yahoo_eventos"))
benchmarks = benchmarks_de_mercado(precos, ler(spark, "bronze.yahoo_simbolos"))
rentab = gold_benchmark_rentabilidade(benchmarks)
registrar_dq(spark, dq.checar_benchmarks(benchmarks, "gold.benchmarks_mercado")
             + dq.checar_rentabilidade(rentab, ["benchmark", "janela_meses"], "gold.benchmark_mercado_rentabilidade"))
gravar(spark, benchmarks, "gold.benchmarks_mercado")
gravar(spark, rentab, "gold.benchmark_mercado_rentabilidade")
display(rentab)
