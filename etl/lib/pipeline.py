"""Ordem das etapas do ETL. Usada por etl/00_run_all.py; o Job (resources/job_etl.yml) tem as mesmas
etapas como tarefas, e tests/test_etl_pipeline.py garante que as duas listas não divergem.
Próximas fases: acrescentar os notebooks novos aqui e no Job."""

DATA_INICIO_PADRAO = "2016-01-01"  # decisoes.md D16; sobrescrito pelo parâmetro data_inicio do Job

ETAPAS = [
    "01_setup",
    "10_bronze_bcb_sgs",
    "11_bronze_tesouro",
    "20_silver_bcb",
    "21_silver_tesouro",
    "30_gold_benchmarks",
    "31_gold_tesouro",
    "39_gold_regras_parametros",
]
