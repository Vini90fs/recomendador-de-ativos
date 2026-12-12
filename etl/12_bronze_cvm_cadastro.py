# Databricks notebook source
# MAGIC %md
# MAGIC # 12 · Bronze · cadastro de fundos (CVM)
# MAGIC Registro de fundo, classe e subclasse (RCVM 175) e extrato das informações (prazo de resgate).
# MAGIC Só as colunas usadas, valores como texto. Coluna ausente, arquivo vazio ou HTTP ≠ 200: `raise`.
# MAGIC Os quatro arquivos são lidos antes da primeira gravação.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from etl.lib import dq  # noqa: E402
from etl.lib.fontes import baixar  # noqa: E402
from etl.lib.fundos import COLUNAS_EXTRATO, URL_EXTRATO, URL_REGISTRO, ler_csv_cvm, ler_registro  # noqa: E402
from etl.lib.spark_io import agora_utc, gravar, registrar_dq  # noqa: E402

# COMMAND ----------

registro = ler_registro(baixar(URL_REGISTRO))
fundo, classe, subclasse = registro["registro_fundo"], registro["registro_classe"], registro["registro_subclasse"]
extrato = ler_csv_cvm(baixar(URL_EXTRATO), COLUNAS_EXTRATO, "extrato_fi.csv")

agora = agora_utc()
for df, url in ((fundo, URL_REGISTRO), (classe, URL_REGISTRO), (subclasse, URL_REGISTRO), (extrato, URL_EXTRATO)):
    df["fonte_url"], df["ingerido_em"] = url, agora

# COMMAND ----------

gravar(spark, fundo, "bronze.cvm_registro_fundo")
gravar(spark, classe, "bronze.cvm_registro_classe")
gravar(spark, subclasse, "bronze.cvm_registro_subclasse")
gravar(spark, extrato, "bronze.cvm_extrato")
registrar_dq(spark, dq.checar_bronze("bronze.cvm_registro_fundo", fundo)
             + dq.checar_bronze("bronze.cvm_registro_classe", classe)
             + dq.checar_bronze("bronze.cvm_registro_subclasse", subclasse)
             + dq.checar_bronze("bronze.cvm_extrato", extrato))
