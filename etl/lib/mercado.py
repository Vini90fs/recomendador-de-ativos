"""Transformações puras (pandas) de preço e provento: bronze.yahoo_* -> silver de FII e benchmark de mercado.

O DY da resposta é proventos de 12 meses sobre o último preço. O da CVM, sobre a cota patrimonial, só confere
a fonte (docs/decisoes.md, D40)."""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from etl.lib import dq, yahoo
from etl.lib.fundos import so_digitos
from etl.lib.transforma import FormatoInesperado

MESES_DY = 12
# Sem negócio há mais que isto (dias corridos), o preço do Yahoo é só o último repetido.
MAX_DIAS_SEM_NEGOCIO = 30
# DY mensal da CVM acima disto é erro de preenchimento (há fundo com 137% num mês). Só afeta a comparação.
MAX_DY_MES_CVM = 0.05
# Erro de escala do Yahoo: até MAX_PREGOES_ERRO pregões com o preço multiplicado ou dividido por 10 ou mais, e depois a
# série volta ao nível anterior. Oscilação real de fundo pouco negociado fica abaixo disso e não é tocada.
FATOR_ERRO_ESCALA = 10.0
MAX_PREGOES_ERRO = 5
# Diferença aceita entre os dois DY, na mesma base.
TOLERANCIA_DY = 0.01


def ler_ref_benchmarks(caminho_ou_buffer) -> pd.DataFrame:
    """etl/seeds/ref_benchmarks.csv, o único lugar com símbolo de benchmark."""
    ref = pd.read_csv(caminho_ou_buffer, comment="#", dtype=str, keep_default_na=False)
    esperadas = ["benchmark", "simbolo", "classe", "descricao"]
    if list(ref.columns) != esperadas:
        raise FormatoInesperado(f"colunas de ref_benchmarks: {list(ref.columns)}, esperado {esperadas}")
    if ref.empty or (ref == "").any().any() or ref["benchmark"].duplicated().any() or ref["simbolo"].duplicated().any():
        raise FormatoInesperado("ref_benchmarks vazio, com campo em branco ou com linha repetida")
    return ref


# ---------------------------------------------------------------- bronze

PRECOS = ["simbolo", "data", "fechamento", "fechamento_ajustado", "volume"]
EVENTOS = ["simbolo", "data", "evento", "valor"]
SIMBOLOS = ["simbolo", "origem", "chave", "resultado", "motivo", "pregoes"]


def tabelas_bronze(resultados: list[dict], chaves: dict[str, tuple[str, str]]) -> dict[str, pd.DataFrame]:
    """Respostas de yahoo.consultar -> {precos, eventos, simbolos}. chaves: simbolo -> (origem, ticker ou benchmark)."""
    precos = [(r["simbolo"], *p) for r in resultados for p in r["precos"]]
    eventos = [(r["simbolo"], d, nome, v) for r in resultados
               for nome, lista in (("provento", r["proventos"]), ("desdobramento", r["desdobramentos"])) for d, v in lista]
    simbolos = [(r["simbolo"], *chaves[r["simbolo"]], r["resultado"], r["motivo"], len(r["precos"])) for r in resultados]
    return {"precos": pd.DataFrame(precos, columns=PRECOS), "eventos": pd.DataFrame(eventos, columns=EVENTOS),
            "simbolos": pd.DataFrame(simbolos, columns=SIMBOLOS)}


# ---------------------------------------------------------------- silver

def _erro_de_escala(v: np.ndarray) -> np.ndarray:
    """Marca os trechos curtos fora de escala entre dois preços do mesmo nível."""
    fora = np.zeros(len(v), dtype=bool)
    i = 1
    while i < len(v):
        base = v[i - 1]
        if max(v[i] / base, base / v[i]) >= FATOR_ERRO_ESCALA:
            for j in range(i + 1, min(i + MAX_PREGOES_ERRO, len(v) - 1) + 1):
                if abs(v[j] / base - 1) <= dq.MAX_SALTO_COTA:
                    fora[i:j] = True
                    i = j
                    break
        i += 1
    return fora


def limpar_precos(precos: pd.DataFrame, eventos: pd.DataFrame) -> pd.DataFrame:
    """Tira os pregões com erro de escala e recalcula fechamento_ajustado a partir dos proventos.

    O ajuste do Yahoo não é usado: um único preço errado na véspera de um provento estraga toda a série para trás.
    Cada provento multiplica os preços anteriores por (1 - valor / último fechamento antes da data ex). Provento
    maior que o preço: ajuste nulo dali para trás."""
    por_simbolo = {k: g for k, g in eventos[eventos["evento"] == "provento"].groupby("simbolo")}
    partes = []
    for s, p in precos.sort_values(["simbolo", "data"]).groupby("simbolo", sort=False):
        p = p[~_erro_de_escala(p["fechamento"].to_numpy(dtype=float))]
        datas, preco = p["data"].to_numpy(), p["fechamento"].to_numpy(dtype=float)
        fator = np.ones(len(p))
        for e in (por_simbolo[s].itertuples() if s in por_simbolo else ()):
            n = int(np.searchsorted(datas, e.data, side="left"))  # pregões antes da data ex
            if n:
                f = 1 - e.valor / preco[n - 1]
                fator[:n] *= f if f > 0 else np.nan
        partes.append(p.assign(fechamento_ajustado=preco * fator))
    return pd.concat(partes, ignore_index=True)


def precos_por_chave(precos: pd.DataFrame, simbolos: pd.DataFrame, origem: str, nome: str) -> pd.DataFrame:
    """Preços dos símbolos de uma origem (fii | benchmark), com o símbolo trocado pela chave."""
    chave = simbolos[simbolos["origem"] == origem].set_index("simbolo")["chave"]
    p = precos[precos["simbolo"].isin(chave.index)].copy()
    p.insert(0, nome, p["simbolo"].map(chave))
    return p.drop(columns="simbolo").sort_values([nome, "data"]).reset_index(drop=True)


def eventos_por_ticker(eventos: pd.DataFrame, simbolos: pd.DataFrame, evento: str) -> pd.DataFrame:
    chave = simbolos[simbolos["origem"] == "fii"].set_index("simbolo")["chave"]
    e = eventos[(eventos["evento"] == evento) & eventos["simbolo"].isin(chave.index)]
    return pd.DataFrame({"ticker": e["simbolo"].map(chave), "data_ex": e["data"], "valor": e["valor"].astype(float)}
                        ).sort_values(["ticker", "data_ex"]).reset_index(drop=True)


DY = ["ticker", "data_ref", "data_preco", "preco", "data_ultimo_negocio", "proventos_12m", "pagamentos_12m", "dy_12m",
      "motivo_nulo", "comparacao_fim", "dy_patrimonial", "dy_cvm", "comparacao_motivo"]


def _comparar_com_cvm(proventos: pd.DataFrame, pregoes: list[date], desdobramentos: pd.DataFrame,
                      cvm: pd.DataFrame | None) -> dict:
    """DY do Yahoo e da CVM na base da CVM: provento do mês sobre a cota patrimonial do mesmo mês, somado em 12 meses."""
    vazio = {"comparacao_fim": None, "dy_patrimonial": None, "dy_cvm": None}
    if cvm is None or cvm.empty:
        return {**vazio, "comparacao_motivo": "sem_informe_cvm"}
    fim = cvm.index.max()
    meses = pd.period_range(end=fim, periods=MESES_DY, freq="M")
    c = cvm.reindex(meses)
    if c.isna().any().any() or (c["vp"] <= 0).any() or (c["dy"] == 0).any():
        return {**vazio, "comparacao_motivo": "dy_da_cvm_nao_preenchido"}
    if not c["dy"].between(0, MAX_DY_MES_CVM).all():
        return {**vazio, "comparacao_motivo": "dy_da_cvm_fora_da_faixa"}
    if pregoes[0] > meses[0].start_time.date():
        return {**vazio, "comparacao_motivo": "historico_insuficiente"}
    # O mês do provento é o da data-com: o último pregão antes da data ex.
    s = pd.Series(pregoes)
    com = [s[s < d].iloc[-1] if (s < d).any() else d for d in proventos["data_ex"]]
    por_mes = proventos["valor"].groupby(pd.PeriodIndex(com, freq="M")).sum() if len(com) else pd.Series(dtype=float)
    # O Yahoo já ajusta o provento antigo pelos desdobramentos seguintes; a cota patrimonial precisa do mesmo ajuste.
    fator = [float(desdobramentos.loc[desdobramentos["data_ex"] > m.end_time.date(), "valor"].prod()) for m in meses]
    vp = c["vp"].to_numpy() / fator
    return {"comparacao_fim": fim.end_time.date(), "dy_patrimonial": float((por_mes.reindex(meses).fillna(0).to_numpy() / vp).sum()),
            "dy_cvm": float(c["dy"].sum()), "comparacao_motivo": None}


def dividend_yield(tickers: pd.DataFrame, precos: pd.DataFrame, proventos: pd.DataFrame, desdobramentos: pd.DataFrame,
                   complemento: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por fundo. dy_12m nulo sempre tem motivo_nulo.

    tickers: [ticker, cnpj, resultado]. complemento: informe mensal da CVM (nomes de coluna da CVM)."""
    data_ref = max(precos["data"])
    inicio = (pd.Timestamp(data_ref) - pd.DateOffset(months=MESES_DY)).date()
    c = complemento.assign(cnpj=so_digitos(complemento["CNPJ_Fundo_Classe"]), versao=pd.to_numeric(complemento["Versao"]))
    c = c[c["cnpj"].isin(tickers["cnpj"])].sort_values("versao").drop_duplicates(["cnpj", "Data_Referencia"], keep="last")
    c = pd.DataFrame({"cnpj": c["cnpj"], "mes": pd.PeriodIndex(c["Data_Referencia"], freq="M"),
                      "dy": pd.to_numeric(c["Percentual_Dividend_Yield_Mes"], errors="coerce").astype(float),
                      "vp": pd.to_numeric(c["Valor_Patrimonial_Cotas"], errors="coerce").astype(float)})
    cvm = {k: g.set_index("mes")[["dy", "vp"]].sort_index() for k, g in c.groupby("cnpj")}
    por_preco = {k: g for k, g in precos.groupby("ticker")}
    por_prov, por_desd = ({k: g for k, g in d.groupby("ticker")} for d in (proventos, desdobramentos))
    linhas = []
    for t in tickers.itertuples():
        p = por_preco.get(t.ticker)
        linha = {**dict.fromkeys(DY), "ticker": t.ticker, "data_ref": data_ref}
        if p is None:
            linha["motivo_nulo"] = "sem_historico_de_preco" if t.resultado != yahoo.FALHA else "fonte_falhou"
            linhas.append({**linha, "comparacao_motivo": "sem_historico_de_preco"})
            continue
        prov = por_prov.get(t.ticker, proventos.iloc[:0])
        negocios = p.loc[p["volume"].fillna(0) > 0, "data"]
        ultimo = negocios.iloc[-1] if len(negocios) else None
        preco = float(p["fechamento"].iloc[-1])
        doze = prov[(prov["data_ex"] > inicio) & (prov["data_ex"] <= data_ref)]
        linha.update(data_preco=p["data"].iloc[-1], preco=preco, data_ultimo_negocio=ultimo,
                     proventos_12m=float(doze["valor"].sum()), pagamentos_12m=len(doze))
        salto = p["fechamento"].pct_change().abs()[(p["data"] > inicio)]
        if ultimo is None or (data_ref - ultimo).days > MAX_DIAS_SEM_NEGOCIO:
            linha["motivo_nulo"] = "sem_negocio_recente"
        elif p["data"].iloc[0] > inicio:
            linha["motivo_nulo"] = "menos_de_12_meses"
        elif not len(doze):
            linha["motivo_nulo"] = "sem_provento_na_fonte"
        elif (salto > dq.MAX_SALTO_COTA).any():
            linha["motivo_nulo"] = "salto_de_preco"
        else:
            linha["dy_12m"] = linha["proventos_12m"] / preco
        linha.update(_comparar_com_cvm(prov, list(p["data"]), por_desd.get(t.ticker, desdobramentos.iloc[:0]), cvm.get(t.cnpj)))
        linhas.append(linha)
    d = pd.DataFrame(linhas, columns=DY, dtype=object)  # object: a contagem com ausentes não vira float
    return d.where(d.notna(), None).sort_values("ticker").reset_index(drop=True)


def benchmarks_de_mercado(precos: pd.DataFrame, simbolos: pd.DataFrame) -> pd.DataFrame:
    """precos: de limpar_precos. Mesmo formato de gold.benchmarks. Usa o fechamento ajustado: retorno com proventos reinvestidos."""
    p = precos_por_chave(precos, simbolos, "benchmark", "benchmark")
    g = p.groupby("benchmark")["fechamento_ajustado"]
    return pd.DataFrame({"benchmark": p["benchmark"], "periodicidade": "diaria", "data": p["data"],
                         "variacao": g.pct_change().fillna(0.0), "indice_acumulado": p["fechamento_ajustado"] / g.transform("first")})

