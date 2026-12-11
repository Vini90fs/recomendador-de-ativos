"""Leitura e gravação Delta a partir dos notebooks (recebe a sessão `spark`; não roda fora do Databricks)."""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd

from etl.lib import dq
from etl.lib.esquemas import ESQUEMAS, nome_completo


def _python(v):
    """Valor pandas/numpy -> tipo Python nativo; NaN/NaT -> None."""
    if v is None or (isinstance(v, float) and np.isnan(v)) or v is pd.NaT:
        return None
    if isinstance(v, np.generic):
        v = v.item()
        return None if isinstance(v, float) and np.isnan(v) else v
    if isinstance(v, pd.Timestamp):
        return v.to_pydatetime()
    return v


def para_spark(spark, pdf: pd.DataFrame, tabela: str):
    esquema, _ = ESQUEMAS[tabela]
    colunas = [c.strip().split(" ")[0] for c in esquema.split(",")]
    if list(pdf.columns) != colunas:
        raise ValueError(f"{tabela}: colunas {list(pdf.columns)} diferem do esquema {colunas}")
    linhas = [tuple(_python(v) for v in linha) for linha in pdf.itertuples(index=False, name=None)]
    return spark.createDataFrame(linhas, esquema)


def gravar(spark, pdf: pd.DataFrame, tabela: str) -> int:
    """Substitui a tabela inteira (idempotente) e grava o comentário do modelo."""
    _, comentario = ESQUEMAS[tabela]
    df = para_spark(spark, pdf, tabela)
    alvo = nome_completo(tabela)
    df.write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(alvo)
    spark.sql(f"COMMENT ON TABLE {alvo} IS '{comentario.replace(chr(39), chr(39) * 2)}'")
    return len(pdf)


def ler(spark, tabela: str) -> pd.DataFrame:
    return spark.table(nome_completo(tabela)).toPandas()


def agora_utc() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def criar_dq_checks(spark) -> None:
    esquema, comentario = ESQUEMAS["gold.dq_checks"]
    spark.sql(f"CREATE TABLE IF NOT EXISTS {nome_completo('gold.dq_checks')} ({esquema}) "
              f"COMMENT '{comentario.replace(chr(39), chr(39) * 2)}'")


def registrar_dq(spark, linhas: list[dict]) -> pd.DataFrame:
    """Substitui em gold.dq_checks as linhas das tabelas checadas (fica a última execução de cada uma),
    mostra o resultado e levanta QualidadeReprovada se houver FALHA."""
    if not linhas:
        raise ValueError("nenhuma checagem para registrar")
    criar_dq_checks(spark)
    pdf = pd.DataFrame(linhas)
    pdf["verificado_em"] = agora_utc()
    tabelas = sorted(pdf["tabela"].unique())
    lista = ", ".join("'" + t.replace("'", "''") + "'" for t in tabelas)
    spark.sql(f"DELETE FROM {nome_completo('gold.dq_checks')} WHERE tabela IN ({lista})")
    para_spark(spark, pdf[["tabela", "checagem", "resultado", "detalhe", "valor", "verificado_em"]],
               "gold.dq_checks").write.mode("append").saveAsTable(nome_completo("gold.dq_checks"))
    print(pdf.drop(columns="verificado_em").to_string(index=False))
    dq.exigir_sem_falha(linhas)
    return pdf
