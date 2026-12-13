# Databricks notebook source
# MAGIC %md
# MAGIC # 17 · Bronze · preços e proventos (Yahoo)
# MAGIC 37 meses de pregões e proventos dos fundos de `bronze.b3_fundos_listados` e dos benchmarks de `ref_benchmarks.csv`.
# MAGIC Não é API oficial: uma passada, com pausa entre as chamadas (cerca de 11 minutos). Símbolo desconhecido vira AVISO.
# MAGIC Benchmark sem preço, 5 falhas seguidas, mais de 5% de falhas ou 40% sem preço: `raise` antes de gravar (D40).

# COMMAND ----------

import os
import sys

RAIZ = os.path.dirname(os.getcwd())
sys.path.insert(0, RAIZ)  # raiz do repo

from datetime import date  # noqa: E402

from etl.lib import dq, yahoo  # noqa: E402
from etl.lib.fii import listados_com_ticker  # noqa: E402
from etl.lib.fontes import FonteIndisponivel  # noqa: E402
from etl.lib.mercado import ler_ref_benchmarks, tabelas_bronze  # noqa: E402
from etl.lib.spark_io import agora_utc, gravar, gravar_lotes, ler, registrar_dq  # noqa: E402

# COMMAND ----------

# Benchmark primeiro: uma chamada só já prova se o Databricks alcança o Yahoo.
HOJE = date.today()
ref = ler_ref_benchmarks(os.path.join(RAIZ, "etl", "seeds", "ref_benchmarks.csv"))
benchmarks = yahoo.consultar_todos(ref["simbolo"].tolist(), HOJE)
for r in benchmarks:
    print(r["simbolo"], r["resultado"], r["motivo"], len(r["precos"]), "pregões")
if any(r["resultado"] != yahoo.OK for r in benchmarks):
    raise FonteIndisponivel(f"Yahoo sem preço de benchmark: {[(r['simbolo'], r['motivo']) for r in benchmarks if r['motivo']]}")

# COMMAND ----------

tickers = listados_com_ticker(ler(spark, "bronze.b3_fundos_listados"))["ticker"].tolist()
fiis = yahoo.consultar_todos([t + yahoo.SUFIXO_B3 for t in tickers], HOJE)
yahoo.exigir_cobertura(fiis)

# COMMAND ----------

chaves = {r.simbolo: ("benchmark", r.benchmark) for r in ref.itertuples()}
chaves |= {t + yahoo.SUFIXO_B3: ("fii", t) for t in tickers}
bronze = tabelas_bronze(benchmarks + fiis, chaves)
simbolos, precos, eventos = bronze["simbolos"], bronze["precos"], bronze["eventos"]
simbolos["fonte_url"], simbolos["ingerido_em"] = yahoo.URL, agora_utc()
registrar_dq(spark, dq.checar_yahoo(simbolos))

LOTE = 100_000
gravar_lotes(spark, (precos.iloc[i:i + LOTE] for i in range(0, len(precos), LOTE)), "bronze.yahoo_precos")
gravar(spark, eventos, "bronze.yahoo_eventos")
gravar(spark, simbolos, "bronze.yahoo_simbolos")
registrar_dq(spark, dq.checar_bronze("bronze.yahoo_precos", precos) + dq.checar_bronze("bronze.yahoo_eventos", eventos))
