# Databricks notebook source
# MAGIC %md
# MAGIC # 25 · Silver · preço, proventos e DY dos FIIs
# MAGIC `silver.fii_dy`: DY de 12 meses sobre o último preço, com motivo quando não dá para calcular, e a conferência com o
# MAGIC DY da CVM na mesma base (cota patrimonial). Decisão D40.

# COMMAND ----------

import os
import sys

RAIZ = os.path.dirname(os.getcwd())
sys.path.insert(0, RAIZ)  # raiz do repo

from datetime import date  # noqa: E402

from etl.lib import dq, mercado  # noqa: E402
from etl.lib.fii import de_bronze, listados_com_ticker  # noqa: E402
from etl.lib.spark_io import gravar, gravar_lotes, ler, registrar_dq  # noqa: E402

# COMMAND ----------

simbolos, eventos = ler(spark, "bronze.yahoo_simbolos"), ler(spark, "bronze.yahoo_eventos")
bruto = ler(spark, "bronze.yahoo_precos")
limpo = mercado.limpar_precos(bruto, eventos)
precos = mercado.precos_por_chave(limpo, simbolos, "fii", "ticker")
proventos = mercado.eventos_por_ticker(eventos, simbolos, "provento")
desdobramentos = mercado.eventos_por_ticker(eventos, simbolos, "desdobramento")
tickers = listados_com_ticker(ler(spark, "bronze.b3_fundos_listados"))[["ticker", "cnpj"]].merge(
    simbolos.loc[simbolos["origem"] == "fii", ["chave", "resultado"]].rename(columns={"chave": "ticker"}), on="ticker")
complemento = de_bronze("mensal_complemento", ler(spark, "bronze.cvm_fii_mensal_complemento"))
dy = mercado.dividend_yield(tickers, precos, proventos, desdobramentos, complemento)
registrar_dq(spark, dq.checar_mercado(precos, dy, date.today(), mercado.TOLERANCIA_DY,
                                      len(bruto) - len(limpo)))

LOTE = 100_000
gravar_lotes(spark, (precos.iloc[i:i + LOTE] for i in range(0, len(precos), LOTE)), "silver.fii_precos")
gravar(spark, proventos, "silver.fii_proventos")
gravar(spark, dy, "silver.fii_dy")
