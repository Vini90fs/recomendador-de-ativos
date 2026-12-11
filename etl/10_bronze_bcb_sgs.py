# Databricks notebook source
# MAGIC %md
# MAGIC # 10 · Bronze · SGS do Banco Central
# MAGIC CDI (12), Selic (11) e IPCA (433) desde `data_inicio`, em janelas (o SGS recusa mais de 10 anos
# MAGIC por consulta diária). Grava o JSON como veio (texto) com fonte e data de ingestão.
# MAGIC Falha de rede, HTTP ≠ 200 ou formato inesperado: `raise` e nada é gravado.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from datetime import date  # noqa: E402

import pandas as pd  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.fontes import baixar  # noqa: E402
from etl.lib.pipeline import DATA_INICIO_PADRAO  # noqa: E402
from etl.lib.spark_io import agora_utc, gravar, registrar_dq  # noqa: E402
from etl.lib.transforma import SERIES_SGS, URL_SGS, janelas, parse_sgs  # noqa: E402

dbutils.widgets.text("data_inicio", DATA_INICIO_PADRAO)
DATA_INICIO = date.fromisoformat(dbutils.widgets.get("data_inicio"))
HOJE = date.today()

# COMMAND ----------

ingerido_em = agora_utc()
linhas = []
for serie in SERIES_SGS:
    url = URL_SGS.format(codigo=serie["codigo"])
    n_serie = 0
    for ini, fim in janelas(DATA_INICIO, HOJE):
        params = {"formato": "json", "dataInicial": ini.strftime("%d/%m/%Y"), "dataFinal": fim.strftime("%d/%m/%Y")}
        fonte_url = f"{url}?formato=json&dataInicial={params['dataInicial']}&dataFinal={params['dataFinal']}"
        for item in parse_sgs(baixar(url, params)):
            linhas.append({"codigo_sgs": serie["codigo"], "indicador": serie["indicador"],
                           "periodicidade": serie["periodicidade"], "data": item["data"], "valor": item["valor"],
                           "fonte_url": fonte_url, "ingerido_em": ingerido_em})
            n_serie += 1
    if n_serie == 0:
        raise RuntimeError(f"SGS {serie['codigo']} ({serie['indicador']}) sem dados desde {DATA_INICIO}")
    print(f"SGS {serie['codigo']} {serie['indicador']}: {n_serie} linhas")

bronze = pd.DataFrame(linhas)

# COMMAND ----------

gravar(spark, bronze, "bronze.bcb_sgs")
registrar_dq(spark, dq.checar_bronze("bronze.bcb_sgs", bronze))
