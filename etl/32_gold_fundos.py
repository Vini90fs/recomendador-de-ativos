# Databricks notebook source
# MAGIC %md
# MAGIC # 32 · Gold · fundos
# MAGIC - `gold.fundos`: um fundo por linha, com as características do motor e a última cota.
# MAGIC - `gold.fundos_historico`: cota, patrimônio e cotistas por dia (só cota > 0).
# MAGIC - `gold.fundos_rentabilidade`: 12/24/36 meses e % do CDI entre as mesmas datas (decisoes.md D26).
# MAGIC - `gold.ref_termos_busca`: abreviações da busca por nome, do seed.
# MAGIC
# MAGIC Depende de `gold.benchmarks` (CDI). FALHA nas checagens: nada é gravado.

# COMMAND ----------

import os
import sys

RAIZ = os.path.dirname(os.getcwd())
sys.path.insert(0, RAIZ)  # raiz do repo

import pandas as pd  # noqa: E402

from etl.lib import dq  # noqa: E402
from etl.lib.esquemas import nome_completo  # noqa: E402
from etl.lib.fundos import gold_fundos, ler_ref_termos, rentabilidade_fundos  # noqa: E402
from etl.lib.spark_io import gravar, gravar_consulta, ler, registrar_dq  # noqa: E402
from etl.lib.transforma import FormatoInesperado  # noqa: E402

REF_TERMOS = ler_ref_termos(os.path.join(RAIZ, "etl", "seeds", "ref_termos_busca.csv"))
# Fundos por leva: cada leva cabe com folga na memória do notebook.
FUNDOS_POR_LEVA = 1000

# COMMAND ----------

HISTORICO = f"""
SELECT i.fundo_id, i.data, i.cota, i.patrimonio, i.cotistas
FROM {nome_completo('silver.fundos_informe')} i
JOIN {nome_completo('silver.fundos_cadastro')} c ON c.fundo_id = i.fundo_id
WHERE i.cota > 0
"""
silver = ler(spark, "silver.fundos_cadastro")
cdi = spark.sql(f"SELECT data, indice_acumulado FROM {nome_completo('gold.benchmarks')} WHERE benchmark = 'cdi'").toPandas()
if cdi.empty:
    raise FormatoInesperado("gold.benchmarks sem a série do CDI")
resumo = spark.sql(f"""
SELECT fundo_id, MIN(data) AS primeira_data, MAX(data) AS data_ref, MAX_BY(cota, data) AS cota,
       MAX_BY(patrimonio, data) AS patrimonio, MAX_BY(cotistas, data) AS cotistas
FROM ({HISTORICO}) GROUP BY fundo_id
""").toPandas()
data_max = max(resumo["data_ref"])

# COMMAND ----------

ids = sorted(silver["fundo_id"])
partes = []
for i in range(0, len(ids), FUNDOS_POR_LEVA):
    leva = ids[i:i + FUNDOS_POR_LEVA]
    cotas = spark.sql(f"SELECT fundo_id, data, cota FROM ({HISTORICO}) "
                      f"WHERE fundo_id BETWEEN '{leva[0]}' AND '{leva[-1]}'").toPandas()
    partes.append(rentabilidade_fundos(leva, cotas, cdi, data_max))
rentab = pd.concat(partes, ignore_index=True)
fundos = gold_fundos(silver, resumo, rentab, data_max)

# COMMAND ----------

estat = spark.sql(f"""
WITH h AS ({HISTORICO}),
     d AS (SELECT fundo_id, data, cota,
                  DATEDIFF(data, LAG(data) OVER (PARTITION BY fundo_id ORDER BY data)) AS dias FROM h)
SELECT COUNT(*) AS linhas, COUNT(*) - COUNT(DISTINCT fundo_id, data) AS chave_repetida,
       COUNT_IF(NOT cota > 0) AS cota_invalida, COUNT(DISTINCT fundo_id) AS fundos,
       COUNT(DISTINCT CASE WHEN dias > {dq.MAX_DIAS_SEM_DADO_DIARIO} THEN fundo_id END) AS fundos_com_buraco
FROM d
""").collect()[0].asDict()
registrar_dq(spark, dq.checar_fundos_gold(fundos, rentab) + dq.checar_fundos_historico(estat)
             + dq.checar_rentabilidade(rentab, ["fundo_id", "janela_meses"], "gold.fundos_rentabilidade")
             + [dq.contagem("gold.ref_termos_busca", REF_TERMOS)])

gravar_consulta(spark, HISTORICO, "gold.fundos_historico")
gravar(spark, rentab, "gold.fundos_rentabilidade")
gravar(spark, REF_TERMOS, "gold.ref_termos_busca")
gravar(spark, fundos, "gold.fundos")
display(spark.sql(f"SELECT classe_fundo, eh_fic, publico_alvo, COUNT(*) AS fundos FROM {nome_completo('gold.fundos')} "
                  "GROUP BY ALL ORDER BY fundos DESC"))
