# Databricks notebook source
# MAGIC %md
# MAGIC # 40 · Gold · FII
# MAGIC `gold.fii`: características do motor por fundo listado. Os cortes do tipo e das contagens vêm de
# MAGIC `gold.parametros` (por isso roda depois da 39): um UPDATE na tabela e esta etapa de novo mudam o resultado.
# MAGIC Traz também preço, DY com aviso e, em `gold.fii_rentabilidade`, 12/24/36 meses contra o benchmark (D42).

# COMMAND ----------

import os
import sys

RAIZ = os.path.dirname(os.getcwd())
sys.path.insert(0, RAIZ)  # raiz do repo

from etl.lib import dq  # noqa: E402
from etl.lib.fii import gold_fii  # noqa: E402
from etl.lib.mercado import com_mercado, ler_ref_benchmarks, rentabilidade_fiis  # noqa: E402
from etl.lib.spark_io import gravar, ler, registrar_dq  # noqa: E402
from src.engine import parametros_de_linhas  # noqa: E402

# COMMAND ----------

parametros = parametros_de_linhas(ler(spark, "gold.parametros").to_dict("records"))
silver = {nome: ler(spark, tabela) for nome, tabela in (
    ("fii", "silver.fii"), ("imoveis", "silver.fii_imoveis"), ("inquilinos", "silver.fii_inquilinos"))}
fii = com_mercado(gold_fii(silver, parametros), ler(spark, "silver.fii_dy"), parametros)

ref = ler_ref_benchmarks(os.path.join(RAIZ, "etl", "seeds", "ref_benchmarks.csv"))
benchmark = ref.loc[ref["classe"] == "fii", "benchmark"].item()  # exatamente um benchmark de FII
serie = ler(spark, "gold.benchmarks_mercado")
rentab = rentabilidade_fiis(fii["ticker"].tolist(), ler(spark, "silver.fii_precos"), benchmark,
                            serie[serie["benchmark"] == benchmark], parametros)

registrar_dq(spark, dq.checar_gold_fii(fii) + dq.checar_dy_do_gold(fii)
             + dq.checar_rentabilidade(rentab, ["ticker", "janela_meses"], "gold.fii_rentabilidade"))
gravar(spark, fii, "gold.fii")
gravar(spark, rentab, "gold.fii_rentabilidade")
