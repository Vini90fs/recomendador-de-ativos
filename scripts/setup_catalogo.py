"""Cria o catálogo arko e os schemas bronze, silver e gold. Idempotente."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.data.db import execute, query  # noqa: E402

STATEMENTS = [
    "CREATE CATALOG IF NOT EXISTS arko",
    "CREATE SCHEMA IF NOT EXISTS arko.bronze",
    "CREATE SCHEMA IF NOT EXISTS arko.silver",
    "CREATE SCHEMA IF NOT EXISTS arko.gold",
]

if __name__ == "__main__":
    for s in STATEMENTS:
        print(">>", s.split(" (")[0][:80])
        execute(s)
    print(query("SHOW SCHEMAS IN arko").to_string(index=False))
