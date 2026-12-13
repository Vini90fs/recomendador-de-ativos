"""Uma consulta do app, do começo ao fim, numa conexão só: análise, histórico e auditoria."""
from __future__ import annotations

import logging
from datetime import date

from src.analise import analisar
from src.data import auditoria, historico
from src.data.ativos import BaseDatabricks
from src.data.db import conexao

log = logging.getLogger(__name__)


def consultar(texto: str, hoje: date, escolha: dict | None = None, prazo: int | None = None,
              perfil: str | None = None) -> dict:
    """Saída de analisar() mais `historico`, `historico_falhou` e `auditada`.

    Falha na análise propaga. Falha no histórico ou na auditoria fica marcada e não derruba o veredito."""
    with conexao() as sessao:
        r = analisar(texto, BaseDatabricks(sessao.query), hoje, escolha, prazo, perfil)
        r.update(historico=None, historico_falhou=False, auditada=True)
        if r["avaliacao"] and r["dados"]:
            try:
                r["historico"] = historico.ler(r["caracteristicas"].get("classe"), r["dados"], hoje, sessao.query)
            except Exception:
                log.exception("Falha ao ler o histórico")
                r["historico_falhou"] = True
        try:
            auditoria.gravar(texto, r, sessao.execute)
        except Exception:
            log.exception("Falha ao gravar a auditoria")
            r["auditada"] = False
    return r
