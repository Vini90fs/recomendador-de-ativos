"""Histórico e rentabilidade do ativo e do benchmark da classe, lidos da gold em tempo de execução. Sem cache."""
from __future__ import annotations

from datetime import date

import pandas as pd

from src.data.ativos import registros

MESES = 38  # a maior janela (36) e a folga do início: o IPCA precisa do mês anterior inteiro
BENCHMARK_DA_CLASSE = {"fii": "ifix_proxy", "fundo": "cdi"}  # no Tesouro, vem de cada título

_JANELAS = "SELECT janela_meses, data_ref, data_inicio, rentabilidade, {extra} motivo_nulo FROM arko.gold.{tabela} WHERE {filtro}"
_FILTRO_TESOURO = "tipo_titulo = :tipo_titulo AND vencimento = :vencimento"  # a chave do título, nunca o nome (D19)
SQL_JANELAS = {
    "fii": _JANELAS.format(tabela="fii_rentabilidade", filtro="ticker = :ticker", extra="rentabilidade_benchmark,"),
    "fundo": _JANELAS.format(tabela="fundos_rentabilidade", filtro="fundo_id = :fundo_id",
                             extra="rentabilidade_benchmark, pct_benchmark,"),
    "tesouro": _JANELAS.format(tabela="tesouro_rentabilidade", filtro=_FILTRO_TESOURO, extra="rentabilidade_benchmark,"),
}
# valor: o que vira rentabilidade. No FII, o preço com proventos reinvestidos (D42).
SQL_PONTOS = {
    "fii": "SELECT data, fechamento_ajustado AS valor FROM arko.gold.fii_historico WHERE ticker = :ticker AND data >= :desde",
    "fundo": "SELECT data, cota AS valor FROM arko.gold.fundos_historico WHERE fundo_id = :fundo_id AND data >= :desde",
    "tesouro": "SELECT data_base AS data, pu_base AS valor, taxa_compra AS taxa FROM arko.gold.tesouro_historico "
               f"WHERE {_FILTRO_TESOURO} AND data_base >= :desde",
}
SQL_BENCHMARK = ("SELECT data, indice_acumulado AS valor, periodicidade FROM arko.gold.{tabela} "
                 "WHERE benchmark = :benchmark AND data >= :desde")
CHAVES = {"fii": ("ticker",), "fundo": ("fundo_id",), "tesouro": ("tipo_titulo", "vencimento")}


def _pontos(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["data", "valor"])
    return df.assign(data=pd.to_datetime(df["data"])).sort_values("data").reset_index(drop=True)


def ler(classe: str, dados: dict, hoje: date, consultar) -> dict | None:
    """{'janelas': [linhas de 12, 24 e 36 meses], 'pontos': df, 'benchmark': nome, 'pontos_benchmark': df}.

    None quando a classe não tem histórico na base (CDB, LCI, LCA, ação)."""
    if classe not in SQL_PONTOS:
        return None
    chave = {c: dados[c] for c in CHAVES[classe]}
    desde = (pd.Timestamp(hoje) - pd.DateOffset(months=MESES)).date()
    benchmark = BENCHMARK_DA_CLASSE.get(classe) or dados.get("benchmark")
    tabela = "benchmarks_mercado" if classe == "fii" else "benchmarks"
    do_benchmark = (consultar(SQL_BENCHMARK.format(tabela=tabela), {"benchmark": benchmark, "desde": desde})
                    if benchmark else pd.DataFrame())
    return {
        "janelas": sorted(registros(consultar(SQL_JANELAS[classe], chave)), key=lambda j: j["janela_meses"]),
        "pontos": _pontos(consultar(SQL_PONTOS[classe], {**chave, "desde": desde})),
        "benchmark": benchmark,
        "pontos_benchmark": _pontos(do_benchmark),
    }
