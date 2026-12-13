"""gold.auditoria: uma linha por consulta feita no app. A tabela é criada por scripts/criar_auditoria.py."""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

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


@dataclass(frozen=True)
class Recentes:
    """O que a aba pública mostra: consultas com ativo identificado e quantas das outras existem (D51)."""
    linhas: list[dict]
    ocultas: int


def recentes(consultar) -> Recentes:
    contagem = registros(consultar(SQL_OCULTAS))
    return Recentes(linhas=registros(consultar(SQL_RECENTES)), ocultas=int(contagem[0]["n"]) if contagem else 0)
