"""Fase 0: cria catálogo arko, schemas bronze/silver/gold e uma tabela de teste. Idempotente."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data.db import execute, query  # noqa: E402

STATEMENTS = [
    "CREATE CATALOG IF NOT EXISTS arko",
    "CREATE SCHEMA IF NOT EXISTS arko.bronze",
    "CREATE SCHEMA IF NOT EXISTS arko.silver",
    "CREATE SCHEMA IF NOT EXISTS arko.gold",
    # Tabela de teste da Fase 0, lida pelo app mínimo. Remover (DROP TABLE) quando o
    # app real substituir a tela de teste; não deve existir na entrega.
    "CREATE OR REPLACE TABLE arko.bronze._smoke (id INT, descricao STRING, criado_em TIMESTAMP)",
    "INSERT INTO arko.bronze._smoke VALUES "
    "(1, 'teste conector', current_timestamp()), "
    "(2, 'teste streamlit', current_timestamp())",
]

if __name__ == "__main__":
    for s in STATEMENTS:
        print(">>", s.split(" (")[0][:80])
        execute(s)
    print(query("SHOW SCHEMAS IN arko").to_string(index=False))
    print(query("SELECT * FROM arko.bronze._smoke ORDER BY id").to_string(index=False))
