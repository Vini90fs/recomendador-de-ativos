"""Cortes de qualidade de dados que o ETL aplica e a tela explica. Não são regras da filosofia: essas ficam em gold.parametros."""

MAX_SALTO_COTA = 0.50  # variação maior que isto num dia é erro de dado ou evento, não retorno
MAX_DIAS_SEM_NEGOCIO = 30  # FII parado há mais tempo que isto fica sem dividend yield e sem rentabilidade
