"""Cria arko.gold.fii_historico, a visão que o gráfico de FII lê. Roda uma vez, com a credencial do dono.

É uma visão, e não uma cópia: mostra sempre a última carga de silver.fii_precos, sem dar ao app acesso à silver.
Sem argumento, só mostra o SQL; com --executar, cria."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DDL = """CREATE VIEW IF NOT EXISTS arko.gold.fii_historico
COMMENT 'Preço diário dos FIIs para o gráfico, só pregões com negócio. fechamento_ajustado: proventos reinvestidos (D42).'
AS SELECT ticker, data, fechamento, fechamento_ajustado
FROM arko.silver.fii_precos
WHERE volume > 0"""

if __name__ == "__main__":
    print(DDL)
    if "--executar" in sys.argv[1:]:
        from src.data.db import execute, query

        execute(DDL)
        print(query("SELECT count(*) AS linhas, count(DISTINCT ticker) AS fundos, max(data) AS ate "
                    "FROM arko.gold.fii_historico").to_string(index=False))
