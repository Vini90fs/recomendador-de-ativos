"""Ordem das etapas do ETL. Usada por etl/00_run_all.py; o Job (resources/job_etl.yml) tem as mesmas
etapas como tarefas, e tests/test_etl_pipeline.py garante que as duas listas não divergem.
Próximas fases: acrescentar os notebooks novos aqui e no Job."""

DATA_INICIO_PADRAO = "2016-01-01"  # decisoes.md D16; sobrescrito pelo parâmetro data_inicio do Job

ETAPAS = [
    "01_setup",
    "10_bronze_bcb_sgs",
    "11_bronze_tesouro",
    "12_bronze_cvm_cadastro",
    "13_bronze_cvm_informe",
    "14_bronze_bcb_instituicoes",
    "15_bronze_b3_fundos",
    "16_bronze_cvm_fii",
    "17_bronze_yahoo",
    "20_silver_bcb",
    "21_silver_tesouro",
    "22_silver_fundos",
    "23_silver_emissores",
    "24_silver_fii",
    "25_silver_fii_mercado",
    "30_gold_benchmarks",
    "31_gold_tesouro",
    "32_gold_fundos",
    "33_gold_ref_emissores",
    "34_gold_benchmarks_mercado",
    "39_gold_regras_parametros",
    "40_gold_fii",  # depois da 39: os cortes de FII vêm de gold.parametros
]
