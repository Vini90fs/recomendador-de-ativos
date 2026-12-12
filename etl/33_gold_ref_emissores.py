# Databricks notebook source
# MAGIC %md
# MAGIC # 33 · Gold · referência de emissores
# MAGIC `gold.ref_emissores`: instituição -> segmento prudencial do BCB, com os apelidos de
# MAGIC `etl/seeds/ref_emissores_aliases.csv` (só nome -> CNPJ; o porte vem do BCB).
# MAGIC Apelido que aponta para CNPJ fora do cadastro ativo: FALHA, nada é gravado.

# COMMAND ----------

import os
import sys

RAIZ = os.path.dirname(os.getcwd())
sys.path.insert(0, RAIZ)  # raiz do repo

from etl.lib import dq  # noqa: E402
from etl.lib.emissores import gold_ref_emissores, ler_aliases  # noqa: E402
from etl.lib.spark_io import gravar, ler, registrar_dq  # noqa: E402

# COMMAND ----------

aliases = ler_aliases(os.path.join(RAIZ, "etl", "seeds", "ref_emissores_aliases.csv"))
ref = gold_ref_emissores(ler(spark, "silver.emissores"), aliases)
registrar_dq(spark, dq.checar_ref_emissores(ref, aliases))
gravar(spark, ref, "gold.ref_emissores")
