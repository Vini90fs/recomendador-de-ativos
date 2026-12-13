"""gold.auditoria: uma linha por consulta feita no app. A tabela é criada por scripts/criar_auditoria.py."""
from __future__ import annotations

import json
import uuid

from src.data.ativos import registros

MAX_ENTRADA = 500
SQL_GRAVAR = """INSERT INTO arko.gold.auditoria
  (consulta_id, consultado_em, entrada, status, caracteristicas, veredito, objetivo, regras)
VALUES (:consulta_id, current_timestamp(), :entrada, :status, :caracteristicas, :veredito, :objetivo, :regras)"""
SQL_RECENTES = """SELECT date_format(from_utc_timestamp(consultado_em, 'America/Sao_Paulo'), 'dd/MM/yyyy HH:mm:ss') AS quando,
  entrada, status, veredito, objetivo, regras, caracteristicas
FROM arko.gold.auditoria WHERE status = 'identificado' ORDER BY consultado_em DESC LIMIT 100"""
SQL_OCULTAS = "SELECT count(*) AS n FROM arko.gold.auditoria WHERE status <> 'identificado'"


def linha(entrada: str, r: dict) -> dict:
    """Parâmetros do INSERT a partir da saída de analisar()."""
    avaliacao = r.get("avaliacao") or {}
    usadas = avaliacao.get("caracteristicas") or r["caracteristicas"]
    regras = [{c: x[c] for c in ("regra_id", "secao", "nome", "efeito")} for x in avaliacao.get("regras_disparadas", [])]
    return {
        "consulta_id": str(uuid.uuid4()),
        "entrada": entrada[:MAX_ENTRADA],
        "status": r["status"],
        "caracteristicas": json.dumps({c: v for c, v in usadas.items() if v is not None}, ensure_ascii=False, default=str),
        "veredito": avaliacao.get("veredito"),
        "objetivo": avaliacao.get("objetivo"),
        "regras": json.dumps(regras, ensure_ascii=False) if avaliacao else None,
    }


def gravar(entrada: str, r: dict, executar) -> None:
    executar(SQL_GRAVAR, linha(entrada, r))


def recentes(consultar) -> tuple[list[dict], int]:
    """(consultas com ativo identificado, quantas das outras existem). A aba é pública: texto que não virou ativo só é contado."""
    return registros(consultar(SQL_RECENTES)), int(consultar(SQL_OCULTAS)["n"].iloc[0])
