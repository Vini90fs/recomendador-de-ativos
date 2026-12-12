"""Transformações puras (pandas) do ETL macro e Tesouro. Sem Spark e sem rede: os notebooks
leem/gravam Delta e chamam estas funções, que os testes exercitam localmente.

Formato inesperado de fonte levanta FormatoInesperado (regra 7 do CLAUDE.md)."""
from __future__ import annotations

import io
import json
import re
from datetime import date, timedelta

import pandas as pd

from etl.lib.dq import MAX_DIAS_SEM_DADO_DIARIO, MAX_DIAS_SEM_DADO_MENSAL


class FormatoInesperado(ValueError):
    """A fonte respondeu, mas não no formato esperado."""


# ---------------------------------------------------------------- SGS (Banco Central)

URL_SGS = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados"

# Séries baixadas. valor do SGS vem em % (ao dia para CDI/Selic, ao mês para IPCA).
SERIES_SGS = [
    {"codigo": 12, "indicador": "cdi", "periodicidade": "diaria"},
    {"codigo": 11, "indicador": "selic", "periodicidade": "diaria"},
    {"codigo": 433, "indicador": "ipca", "periodicidade": "mensal"},
]

# O SGS recusa janelas de mais de 10 anos em séries diárias; 5 anos dá folga.
ANOS_POR_JANELA_SGS = 5


def janelas(inicio: date, fim: date, anos: int = ANOS_POR_JANELA_SGS) -> list[tuple[date, date]]:
    """Divide [inicio, fim] em janelas consecutivas de até `anos` anos, sem sobreposição."""
    if inicio > fim:
        raise ValueError(f"inicio {inicio} depois de fim {fim}")
    saida, ini = [], inicio
    while ini <= fim:
        prox = (pd.Timestamp(ini) + pd.DateOffset(years=anos)).date()
        fim_janela = min(fim, prox - timedelta(days=1))
        saida.append((ini, fim_janela))
        ini = prox
    return saida


def parse_sgs(conteudo: bytes) -> list[dict]:
    """Corpo JSON do SGS -> [{'data': 'dd/mm/aaaa', 'valor': '0.052496'}] (strings, como vieram)."""
    try:
        dados = json.loads(conteudo)
    except (ValueError, UnicodeDecodeError) as e:
        raise FormatoInesperado(f"SGS não devolveu JSON: {conteudo[:200]!r}") from e
    if not isinstance(dados, list):
        raise FormatoInesperado(f"SGS devolveu {type(dados).__name__}, esperado lista: {str(dados)[:300]}")
    for item in dados:
        if not isinstance(item, dict) or set(item) != {"data", "valor"}:
            raise FormatoInesperado(f"item do SGS fora do formato: {str(item)[:200]}")
    return [{"data": str(i["data"]), "valor": str(i["valor"])} for i in dados]


def exigir_dados_na_janela(itens: list[dict], indicador: str, inicio: date, fim: date) -> list[dict]:
    """Devolve os itens; janela sem nenhum dado levanta FormatoInesperado (a série ficaria com buraco)."""
    if not itens:
        raise FormatoInesperado(f"SGS {indicador}: nenhum dado na janela {inicio} a {fim}")
    return itens


RE_DATA_BR = re.compile(r"^\d{2}/\d{2}/\d{4}$")


def data_br(texto: str) -> date:
    if not isinstance(texto, str) or not RE_DATA_BR.match(texto.strip()):
        raise FormatoInesperado(f"data fora do formato dd/mm/aaaa: {texto!r}")
    d, m, a = texto.strip().split("/")
    return date(int(a), int(m), int(d))


RE_NUM_PONTO = re.compile(r"^-?\d+(\.\d+)?$")
RE_NUM_VIRGULA = re.compile(r"^-?\d+(,\d+)?$")


def numero(texto: str, decimal: str) -> float:
    """Converte número como texto, exigindo o separador decimal da fonte (sem milhar)."""
    t = texto.strip() if isinstance(texto, str) else texto
    regex = RE_NUM_PONTO if decimal == "." else RE_NUM_VIRGULA
    if not isinstance(t, str) or not regex.match(t):
        raise FormatoInesperado(f"número fora do formato (decimal '{decimal}'): {texto!r}")
    return float(t.replace(",", "."))


def silver_indicadores(bronze: pd.DataFrame) -> pd.DataFrame:
    """bronze.bcb_sgs -> silver.indicadores: tipado, valor como fração, sem duplicatas exatas."""
    if bronze.empty:
        raise FormatoInesperado("bronze.bcb_sgs vazia")
    df = pd.DataFrame({
        "indicador": bronze["indicador"],
        "periodicidade": bronze["periodicidade"],
        "data": bronze["data"].map(data_br),
        "valor": bronze["valor"].map(lambda v: numero(v, ".") / 100.0),
    })
    df = df.drop_duplicates().sort_values(["indicador", "data"]).reset_index(drop=True)
    return df


# ---------------------------------------------------------------- Tesouro Direto

URL_TESOURO = ("https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/"
               "resource/796d2059-14e9-44e3-80c9-2d9e30b405c1/download/PrecoTaxaTesouroDireto.csv")

COLUNAS_TESOURO = {
    "Tipo Titulo": "tipo_titulo",
    "Data Vencimento": "data_vencimento",
    "Data Base": "data_base",
    "Taxa Compra Manha": "taxa_compra_manha",
    "Taxa Venda Manha": "taxa_venda_manha",
    "PU Compra Manha": "pu_compra_manha",
    "PU Venda Manha": "pu_venda_manha",
    "PU Base Manha": "pu_base_manha",
}


def parse_tesouro_csv(conteudo: bytes) -> pd.DataFrame:
    """CSV do Tesouro -> DataFrame de strings, colunas renomeadas para snake_case (valores intactos)."""
    try:
        texto = conteudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        texto = conteudo.decode("latin-1")
    df = pd.read_csv(io.StringIO(texto), sep=";", dtype=str, keep_default_na=False)
    if list(df.columns) != list(COLUNAS_TESOURO):
        raise FormatoInesperado(f"cabeçalho do CSV do Tesouro mudou: {list(df.columns)}")
    if df.empty:
        raise FormatoInesperado("CSV do Tesouro sem linhas")
    return df.rename(columns=COLUNAS_TESOURO)


def ler_ref_tesouro(caminho_ou_buffer) -> pd.DataFrame:
    """etl/seeds/ref_tesouro_tipos.csv (linhas com # são o cabeçalho de fonte)."""
    ref = pd.read_csv(caminho_ou_buffer, comment="#", dtype=str, keep_default_na=False)
    esperadas = ["tipo_titulo", "tipo", "classe", "emissor", "emissor_segmento", "isento_ir",
                 "indexador", "paga_cupom", "benchmark"]
    if list(ref.columns) != esperadas:
        raise FormatoInesperado(f"colunas de ref_tesouro_tipos: {list(ref.columns)}, esperado {esperadas}")
    if ref["tipo_titulo"].duplicated().any():
        raise FormatoInesperado("tipo_titulo repetido em ref_tesouro_tipos")
    for col in ("paga_cupom", "isento_ir"):
        if not ref[col].isin(["true", "false"]).all():
            raise FormatoInesperado(f"{col} deve ser true/false em ref_tesouro_tipos")
        ref[col] = ref[col] == "true"
    for col in esperadas:  # benchmark é o único opcional (indexador sem série carregada)
        if col != "benchmark" and (ref[col].astype(str).str.strip() == "").any():
            raise FormatoInesperado(f"{col} vazio em ref_tesouro_tipos")
    ref["benchmark"] = ref["benchmark"].replace("", None)
    return ref


def silver_tesouro(bronze: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    """bronze.tesouro_precos_taxas -> silver.tesouro_precos_taxas. Taxas como fração.
    Tipo de título fora de ref_tesouro_tipos levanta FormatoInesperado."""
    if bronze.empty:
        raise FormatoInesperado("bronze.tesouro_precos_taxas vazia")
    desconhecidos = sorted(set(bronze["tipo_titulo"]) - set(ref["tipo_titulo"]))
    if desconhecidos:
        raise FormatoInesperado(f"tipos de título sem mapeamento em ref_tesouro_tipos.csv: {desconhecidos}")
    df = pd.DataFrame({
        "tipo_titulo": bronze["tipo_titulo"],
        "vencimento": bronze["data_vencimento"].map(data_br),
        "data_base": bronze["data_base"].map(data_br),
        "taxa_compra": bronze["taxa_compra_manha"].map(lambda v: numero(v, ",") / 100.0),
        "taxa_venda": bronze["taxa_venda_manha"].map(lambda v: numero(v, ",") / 100.0),
        "pu_compra": bronze["pu_compra_manha"].map(lambda v: numero(v, ",")),
        "pu_venda": bronze["pu_venda_manha"].map(lambda v: numero(v, ",")),
        "pu_base": bronze["pu_base_manha"].map(lambda v: numero(v, ",")),
    })
    return df.drop_duplicates().sort_values(["tipo_titulo", "vencimento", "data_base"]).reset_index(drop=True)


def nomes_titulos(pares: pd.DataFrame) -> pd.DataFrame:
    """[tipo_titulo, vencimento] únicos -> + titulo. Nome de exibição montado dos dados: tipo + ano de
    vencimento; se o mesmo tipo tem dois vencimentos no mesmo ano, usa a data completa (dd/mm/aaaa)."""
    p = pares[["tipo_titulo", "vencimento"]].drop_duplicates().copy()
    p["_ano"] = [v.year for v in p["vencimento"]]
    colide = p.duplicated(["tipo_titulo", "_ano"], keep=False)
    p["titulo"] = [f"{t} {v.strftime('%d/%m/%Y') if c else v.year}"
                   for t, v, c in zip(p["tipo_titulo"], p["vencimento"], colide)]
    return p.drop(columns="_ano")


def _desde(silver: pd.DataFrame, data_inicio: date) -> pd.DataFrame:
    df = silver[silver["data_base"] >= data_inicio]
    return df.merge(nomes_titulos(df), on=["tipo_titulo", "vencimento"], how="left")


def gold_tesouro_historico(silver: pd.DataFrame, ref: pd.DataFrame, data_inicio: date) -> pd.DataFrame:
    df = _desde(silver, data_inicio).merge(ref[["tipo_titulo", "indexador"]], on="tipo_titulo", how="left")
    return df[["titulo", "tipo_titulo", "indexador", "vencimento", "data_base",
               "taxa_compra", "taxa_venda", "pu_compra", "pu_venda", "pu_base"]].reset_index(drop=True)


def gold_tesouro_titulos(silver: pd.DataFrame, ref: pd.DataFrame, data_inicio: date) -> pd.DataFrame:
    """Uma linha por título negociado desde data_inicio, com a cotação mais recente.
    `ativo` = o título aparece na data_base mais recente do arquivo inteiro.
    `em_oferta` = ativo e com PU de compra (taxa 0 é legítima no pós-fixado: não indica fora de oferta)."""
    ultima_base = silver["data_base"].max()
    base = _desde(silver, data_inicio)
    ult = base.sort_values("data_base").groupby(["tipo_titulo", "vencimento"], as_index=False).tail(1)
    df = ult.merge(ref, on="tipo_titulo", how="left")
    df["vencimento_ano"] = [v.year for v in df["vencimento"]]
    df["data_ref"] = df["data_base"]
    df["ativo"] = df["data_base"] == ultima_base
    df["em_oferta"] = df["ativo"] & (df["pu_compra"] > 0)
    cols = ["titulo", "tipo_titulo", "tipo", "classe", "emissor", "emissor_segmento", "isento_ir",
            "indexador", "vencimento", "vencimento_ano", "data_ref", "taxa_compra", "taxa_venda",
            "pu_compra", "pu_venda", "pu_base", "ativo", "em_oferta", "paga_cupom", "benchmark"]
    return df[cols].sort_values(["tipo_titulo", "vencimento"]).reset_index(drop=True)


# ---------------------------------------------------------------- índices e rentabilidade

JANELAS_MESES = (12, 24, 36)
# Distância máxima (dias corridos) entre o início pedido da janela e o ponto usado.
TOLERANCIA_INICIO_DIAS = {"diaria": MAX_DIAS_SEM_DADO_DIARIO, "mensal": MAX_DIAS_SEM_DADO_MENSAL}


def indice_acumulado(serie: pd.DataFrame) -> pd.DataFrame:
    """[data, valor (fração do período)] -> + indice_acumulado = prod(1 + valor), base 1 antes do 1º período."""
    s = serie.sort_values("data").reset_index(drop=True).copy()
    s["indice_acumulado"] = (1.0 + s["valor"]).cumprod()
    return s


def valor_em(datas: pd.Series, valores: pd.Series, alvo: date) -> tuple[date, float] | None:
    """Último ponto com data <= alvo; None se a série começa depois do alvo."""
    mask = datas <= alvo
    if not mask.any():
        return None
    i = datas[mask].index[-1]
    return datas[i], float(valores[i])


def _inicio_alvo(fim: date, meses: int) -> date:
    return (pd.Timestamp(fim) - pd.DateOffset(months=meses)).date()


def rentabilidade(datas: pd.Series, valores: pd.Series, data_ref: date, meses: int,
                  tolerancia_dias: int) -> dict | None:
    """Variação de `valores` (índice ou PU) em `meses` meses terminando no último ponto <= data_ref.
    A janela parte da data desse ponto (não de data_ref), para série mensal cobrir meses cheios.
    None quando a série não cobre o início da janela ou quando o ponto mais próximo antes dele está a mais
    de `tolerancia_dias` (buraco na série: a janela seria maior que a anunciada)."""
    datas = pd.Series(list(datas)).reset_index(drop=True)
    valores = pd.Series(list(valores)).reset_index(drop=True)
    fim = valor_em(datas, valores, data_ref)
    if fim is None:
        return None
    inicio_alvo = _inicio_alvo(fim[0], meses)
    ini = valor_em(datas, valores, inicio_alvo)
    if ini is None or ini[1] <= 0 or (inicio_alvo - ini[0]).days > tolerancia_dias:
        return None
    return {"data_inicio": ini[0], "data_fim": fim[0], "rentabilidade": fim[1] / ini[1] - 1.0}


def gold_benchmarks(indicadores: pd.DataFrame, data_inicio: date) -> pd.DataFrame:
    """silver.indicadores -> gold.benchmarks (benchmark, periodicidade, data, variacao, indice_acumulado)."""
    partes = []
    for (ind, per), grupo in indicadores[indicadores["data"] >= data_inicio].groupby(["indicador", "periodicidade"]):
        s = indice_acumulado(grupo[["data", "valor"]])
        s.insert(0, "benchmark", ind)
        s.insert(1, "periodicidade", per)
        partes.append(s.rename(columns={"valor": "variacao"}))
    return pd.concat(partes, ignore_index=True)


def gold_benchmark_rentabilidade(benchmarks: pd.DataFrame) -> pd.DataFrame:
    linhas = []
    for bm, g in benchmarks.groupby("benchmark"):
        g = g.sort_values("data")
        data_ref = g["data"].iloc[-1]
        tolerancia = TOLERANCIA_INICIO_DIAS[g["periodicidade"].iloc[0]]
        for meses in JANELAS_MESES:
            r = rentabilidade(g["data"], g["indice_acumulado"], data_ref, meses, tolerancia)
            linhas.append({"benchmark": bm, "janela_meses": meses, "data_ref": data_ref,
                           "data_inicio": r["data_inicio"] if r else None,
                           "rentabilidade": r["rentabilidade"] if r else None})
    return pd.DataFrame(linhas)


def gold_tesouro_rentabilidade(historico: pd.DataFrame, titulos: pd.DataFrame,
                               benchmarks: pd.DataFrame) -> pd.DataFrame:
    """Rentabilidade do PU base em 12/24/36 meses por título ativo, ao lado do benchmark do indexador.
    Null com motivo: título com fluxo intermediário (decisoes.md D17), histórico curto ou buraco no
    início da janela (decisoes.md D18)."""
    linhas = []
    hist = {k: g.sort_values("data_base") for k, g in historico.groupby("titulo")}
    bms = {k: g.sort_values("data") for k, g in benchmarks.groupby("benchmark")}
    ativos = titulos[titulos["ativo"]]
    sem_serie = sorted(set(ativos["benchmark"].dropna()) - set(bms))
    if sem_serie:
        raise FormatoInesperado(f"benchmark de ref_tesouro_tipos sem série em gold.benchmarks: {sem_serie}")
    for t in ativos.itertuples():
        h = hist[t.titulo]  # todo título ativo tem ao menos a cotação de data_ref
        bm = bms[t.benchmark] if pd.notna(t.benchmark) else None
        for meses in JANELAS_MESES:
            linha = {"titulo": t.titulo, "tipo_titulo": t.tipo_titulo, "vencimento": t.vencimento,
                     "janela_meses": meses, "data_ref": t.data_ref, "data_inicio": None,
                     "rentabilidade": None, "benchmark": t.benchmark, "rentabilidade_benchmark": None,
                     "motivo_nulo": None}
            r = None if t.paga_cupom else rentabilidade(h["data_base"], h["pu_base"], t.data_ref, meses,
                                                        TOLERANCIA_INICIO_DIAS["diaria"])
            if t.paga_cupom:
                linha["motivo_nulo"] = "paga_cupom"
            elif r is None:
                curto = h["data_base"].iloc[0] > _inicio_alvo(t.data_ref, meses)
                linha["motivo_nulo"] = "historico_insuficiente" if curto else "buraco_no_inicio_da_janela"
            else:
                linha["data_inicio"] = r["data_inicio"]
                linha["rentabilidade"] = r["rentabilidade"]
            if bm is not None:
                rb = rentabilidade(bm["data"], bm["indice_acumulado"], t.data_ref, meses,
                                   TOLERANCIA_INICIO_DIAS[bm["periodicidade"].iloc[0]])
                linha["rentabilidade_benchmark"] = rb["rentabilidade"] if rb else None
            linhas.append(linha)
    return pd.DataFrame(linhas)
