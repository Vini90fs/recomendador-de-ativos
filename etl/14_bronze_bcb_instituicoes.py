# Databricks notebook source
# MAGIC %md
# MAGIC # 14 · Bronze · instituições do Banco Central
# MAGIC Cadastro do IF.data (API Olinda, `IfDataCadastro`): CNPJ raiz, nome, conglomerado e segmento prudencial.
# MAGIC Usa o trimestre mais recente já publicado. Nenhum trimestre publicado, coluna ausente ou HTTP ≠ 200: `raise`.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from datetime import date  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.emissores import baixar_cadastro  # noqa: E402
from etl.lib.fontes import baixar  # noqa: E402
from etl.lib.spark_io import agora_utc, gravar, registrar_dq  # noqa: E402

# COMMAND ----------

cadastro, url = baixar_cadastro(baixar, date.today())
cadastro["fonte_url"], cadastro["ingerido_em"] = url, agora_utc()
print(f"{len(cadastro)} instituições, posição {cadastro['ano_mes'].iloc[0]}")

gravar(spark, cadastro, "bronze.bcb_instituicoes")
registrar_dq(spark, dq.checar_bronze("bronze.bcb_instituicoes", cadastro))
