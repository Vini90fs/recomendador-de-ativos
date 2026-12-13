# Databricks notebook source
# MAGIC %md
# MAGIC # Fase 0: teste de acesso às fontes públicas
# MAGIC Faz uma requisição leve a cada fonte e reporta status HTTP, bytes lidos e tempo.
# MAGIC Não grava nada. Arquivos grandes são lidos só no primeiro bloco (stream).

# COMMAND ----------

import csv
import os
import time

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; etl-smoke-test/0.1)"}
AMOSTRA_BYTES = 64 * 1024

# Símbolo de benchmark nunca fica no código: vem do seed.
with open(os.path.join(os.getcwd(), "seeds", "ref_benchmarks.csv"), encoding="utf-8") as f:
    SIMBOLO = next(csv.DictReader(x for x in f if not x.startswith("#")))["simbolo"]

FONTES = [
    ("SGS BCB (CDI, série 12)",
     "https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados/ultimos/5?formato=json"),
    ("Tesouro Transparente (preço/taxa TD)",
     "https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/"
     "resource/796d2059-14e9-44e3-80c9-2d9e30b405c1/download/PrecoTaxaTesouroDireto.csv"),
    ("CVM (cadastro de fundos)",
     "https://dados.cvm.gov.br/dados/FI/CAD/DADOS/cad_fi.csv"),
    ("CVM (índice informe diário)",
     "https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/"),
    ("Yahoo Finance (benchmark do seed)",
     f"https://query1.finance.yahoo.com/v8/finance/chart/{SIMBOLO}?range=5d&interval=1d"),
]

# COMMAND ----------

resultados = []
for nome, url in FONTES:
    t0 = time.time()
    try:
        with requests.get(url, headers=HEADERS, timeout=60, stream=True) as r:
            bloco = next(r.iter_content(AMOSTRA_BYTES), b"")
            trecho = bloco[:120].decode("latin-1", errors="replace").replace("\n", " | ")
            resultados.append((nome, r.status_code, "OK" if r.ok else "FALHA",
                               len(bloco), round(time.time() - t0, 2), trecho))
    except Exception as e:  # registra a falha, sem contornar
        resultados.append((nome, None, "ERRO", 0, round(time.time() - t0, 2),
                           f"{type(e).__name__}: {str(e)[:200]}"))

for linha in resultados:
    print(" ; ".join(str(x) for x in linha))

# COMMAND ----------

df = spark.createDataFrame(
    resultados,
    "fonte string, http_status int, resultado string, bytes_amostra long, segundos double, trecho string",
)
display(df)

# COMMAND ----------

import json

dbutils.notebook.exit(json.dumps(resultados, ensure_ascii=False))
