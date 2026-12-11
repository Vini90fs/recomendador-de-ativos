# Databricks notebook source
# MAGIC %md
# MAGIC # 11 · Bronze · Tesouro Direto
# MAGIC `PrecoTaxaTesouroDireto.csv` (Tesouro Transparente) inteiro, valores como texto, com fonte e data de ingestão.
# MAGIC Cabeçalho diferente do esperado, arquivo vazio ou HTTP ≠ 200: `raise` e nada é gravado.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from etl.lib import dq  # noqa: E402
from etl.lib.fontes import baixar  # noqa: E402
from etl.lib.spark_io import agora_utc, gravar, registrar_dq  # noqa: E402
from etl.lib.transforma import URL_TESOURO, parse_tesouro_csv  # noqa: E402

# COMMAND ----------

bronze = parse_tesouro_csv(baixar(URL_TESOURO))
bronze["fonte_url"] = URL_TESOURO
bronze["ingerido_em"] = agora_utc()
print(f"{len(bronze)} linhas")

# COMMAND ----------

gravar(spark, bronze, "bronze.tesouro_precos_taxas")
registrar_dq(spark, dq.checar_bronze("bronze.tesouro_precos_taxas", bronze))
