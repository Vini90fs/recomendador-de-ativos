"""Seeds de regras e parâmetros -> linhas de gold.regras e gold.parametros. Puro (sem Spark)."""
from __future__ import annotations

import pandas as pd

from src.engine import carregar


def tabelas_de_configuracao(linhas_regras: list[dict], linhas_parametros: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Valida com carregar() (levanta ConfiguracaoInvalida) e devolve o que vai para as tabelas: o texto do
    CSV, com prioridade e ativa já convertidas pelo motor. Assim a tabela nunca diverge do que foi validado
    (ex.: ativa = 'nao' vira False, e não null, que o motor leria como ativa)."""
    regras, _ = carregar(linhas_regras, linhas_parametros)
    df_regras = pd.DataFrame(linhas_regras)
    df_regras["prioridade"] = [r["prioridade"] for r in regras]
    df_regras["ativa"] = [r["ativa"] for r in regras]
    return df_regras, pd.DataFrame(linhas_parametros)
