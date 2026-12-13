# Databricks notebook source
# MAGIC %md
# MAGIC # 16 · Bronze · informes de FII (CVM)
# MAGIC Informes mensal e trimestral, ano corrente e anterior. Só as colunas usadas, valores como texto.
# MAGIC Arquivo ou coluna ausente e HTTP ≠ 200: `raise`. Tudo é lido antes da primeira gravação.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from datetime import date  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.fii import TABELAS, baixar_informes, para_bronze  # noqa: E402
from etl.lib.fontes import baixar  # noqa: E402
from etl.lib.spark_io import agora_utc, gravar, registrar_dq  # noqa: E402

# COMMAND ----------

informes = {nome: para_bronze(df) for nome, df in baixar_informes(baixar, date.today()).items()}
agora = agora_utc()
checagens = []
for nome in TABELAS:
    df, tabela = informes[nome], f"bronze.cvm_fii_{nome}"
    df["ingerido_em"] = agora
    gravar(spark, df, tabela)
    checagens += dq.checar_bronze(tabela, df)
registrar_dq(spark, checagens)
