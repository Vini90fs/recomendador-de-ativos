# Databricks notebook source
# MAGIC %md
# MAGIC # 15 · Bronze · fundos listados na B3
# MAGIC Ticker, CNPJ, nome e categoria (FII, Fiagro, FI-Infra) do serviço usado pela página "Fundos listados" da B3.
# MAGIC Não é uma API documentada: se o formato mudar, a etapa falha com `FormatoInesperado` antes de gravar (D37).

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from etl.lib import dq  # noqa: E402
from etl.lib.b3 import URL_BASE, baixar_fundos_listados  # noqa: E402
from etl.lib.fontes import baixar  # noqa: E402
from etl.lib.spark_io import agora_utc, gravar, registrar_dq  # noqa: E402

# COMMAND ----------

listados = baixar_fundos_listados(baixar)
listados["fonte_url"], listados["ingerido_em"] = URL_BASE, agora_utc()
print(listados["categoria"].value_counts().to_string())

gravar(spark, listados, "bronze.b3_fundos_listados")
registrar_dq(spark, dq.checar_bronze("bronze.b3_fundos_listados", listados))
