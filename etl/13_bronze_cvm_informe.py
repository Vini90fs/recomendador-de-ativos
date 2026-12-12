# Databricks notebook source
# MAGIC %md
# MAGIC # 13 · Bronze · informe diário de fundos (CVM)
# MAGIC Um zip por mês, últimos 36 meses mais folga, só os fundos do universo (decisoes.md D21). Um mês por vez na
# MAGIC memória; a tabela só é trocada depois do último mês (`gravar_lotes`). Qualquer mês que falhe: `raise`.
# MAGIC
# MAGIC O parâmetro `meses_informe` reduz a carga num teste (ex.: 2); vazio usa o padrão.

# COMMAND ----------

import os
import sys

sys.path.insert(0, os.path.dirname(os.getcwd()))  # raiz do repo

from datetime import date  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.fontes import baixar  # noqa: E402
from etl.lib.fundos import MESES_INFORME, URL_INFORME, ler_informe, meses_informe, universo  # noqa: E402
from etl.lib.spark_io import agora_utc, gravar_lotes, ler, registrar_dq  # noqa: E402

dbutils.widgets.text("meses_informe", "")
MESES = meses_informe(date.today(), int(dbutils.widgets.get("meses_informe") or MESES_INFORME))

# COMMAND ----------

cnpjs = set(universo(ler(spark, "bronze.cvm_registro_classe"), ler(spark, "bronze.cvm_registro_subclasse"))["cnpj"])
print(f"{len(cnpjs)} CNPJs no universo; {len(MESES)} meses, de {MESES[0]} a {MESES[-1]}")
linhas_por_mes = {}


def lotes():
    for mes in MESES:
        url = URL_INFORME.format(mes=mes)
        df = ler_informe(baixar(url), mes, cnpjs)
        df.insert(0, "mes", mes)
        df["fonte_url"], df["ingerido_em"] = url, agora_utc()
        linhas_por_mes[mes] = len(df)
        print(f"{mes}: {len(df)} linhas", flush=True)
        yield df


total = gravar_lotes(spark, lotes(), "bronze.cvm_informe_diario")

# COMMAND ----------

registrar_dq(spark, [
    dq.linha("bronze.cvm_informe_diario", "linhas", dq.OK, f"{total} linhas", total),
    dq.linha("bronze.cvm_informe_diario", "meses", dq.OK if len(linhas_por_mes) == len(MESES) else dq.FALHA,
             f"{len(linhas_por_mes)} de {len(MESES)}, {MESES[0]} a {MESES[-1]}", len(linhas_por_mes)),
])
