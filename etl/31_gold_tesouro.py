# Databricks notebook source
# MAGIC %md
# MAGIC # 31 · Gold · Tesouro Direto
# MAGIC - `gold.tesouro_titulos`: um título por linha, cotação mais recente e características do motor.
# MAGIC - `gold.tesouro_historico`: taxa e PU diários desde `data_inicio` (inclui títulos com cupom, para o gráfico da taxa).
# MAGIC - `gold.tesouro_rentabilidade`: PU em 12/24/36 meses × benchmark; null para quem paga cupom (decisoes.md D17).
# MAGIC
# MAGIC Depende de `gold.benchmarks`. FALHA nas checagens: nada é gravado.

# COMMAND ----------

import os
import sys

RAIZ = os.path.dirname(os.getcwd())
sys.path.insert(0, RAIZ)  # raiz do repo

from datetime import date  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.pipeline import DATA_INICIO_PADRAO  # noqa: E402
from etl.lib.spark_io import gravar, ler, registrar_dq  # noqa: E402
from etl.lib.transforma import (gold_tesouro_historico, gold_tesouro_rentabilidade,  # noqa: E402
                                gold_tesouro_titulos, ler_ref_tesouro)

dbutils.widgets.text("data_inicio", DATA_INICIO_PADRAO)
DATA_INICIO = date.fromisoformat(dbutils.widgets.get("data_inicio"))
REF = ler_ref_tesouro(os.path.join(RAIZ, "etl", "seeds", "ref_tesouro_tipos.csv"))

# COMMAND ----------

silver = ler(spark, "silver.tesouro_precos_taxas")
historico = gold_tesouro_historico(silver, REF, DATA_INICIO)
titulos = gold_tesouro_titulos(silver, REF, DATA_INICIO)
rentab = gold_tesouro_rentabilidade(historico, titulos, ler(spark, "gold.benchmarks"))

registrar_dq(spark, dq.checar_tesouro_titulos(titulos) + dq.checar_tesouro_historico(historico)
             + dq.checar_rentabilidade(rentab, ["titulo", "janela_meses"], "gold.tesouro_rentabilidade"))
gravar(spark, titulos, "gold.tesouro_titulos")
gravar(spark, historico, "gold.tesouro_historico")
gravar(spark, rentab, "gold.tesouro_rentabilidade")
display(titulos[titulos["ativo"]])
