"""Checagens de qualidade (decisoes.md D18). Cada função devolve linhas para gold.dq_checks:
{tabela, checagem, resultado (OK|AVISO|FALHA), detalhe, valor}. O notebook acrescenta verificado_em,
grava e, se houver FALHA, levanta QualidadeReprovada antes de gravar a gold."""
from __future__ import annotations

from datetime import date

import pandas as pd

from src.limites import MAX_SALTO_COTA

OK, AVISO, FALHA = "OK", "AVISO", "FALHA"

# Série diária (dias úteis): fim de semana + feriado prolongado (Carnaval sex->qua) = 5 dias corridos.
MAX_DIAS_SEM_DADO_DIARIO = 5
# Série diária sem dado novo há mais que isto (dias corridos) indica fonte parada.
MAX_DIAS_ATRASO_DIARIO = 10
# Série mensal: distância máxima (dias corridos) entre dois pontos consecutivos.
MAX_DIAS_SEM_DADO_MENSAL = 31
# IPCA é publicado por volta do dia 10 do mês seguinte: o último mês pode ter até ~75 dias.
MAX_DIAS_ATRASO_MENSAL = 75
# Cadastro de instituições do BCB: trimestral, publicado com alguns meses de atraso.
MAX_DIAS_ATRASO_CADASTRO_BCB = 270
# Informe mensal de FII: o do mês sai até o dia 15 do mês seguinte.
MAX_DIAS_ATRASO_INFORME_FII = 75
# Fundo: variação acima disto entre duas cotas seguidas é tratada como desdobramento, amortização ou erro, e
# a rentabilidade da janela fica nula. Limite de qualidade de dado, não regra da filosofia (decisoes.md D25).
# 30% seria pouco: em 26/10/2026 o Ibovespa caiu 13,9%, a mediana dos fundos de ações caiu 16,6% e 166 fundos
# caíram mais de 30%. Com 50%, 9 fundos daquele dia ainda ficam sem rentabilidade.


class QualidadeReprovada(RuntimeError):
    """Alguma checagem deu FALHA."""


def linha(tabela: str, checagem: str, resultado: str, detalhe: str = "", valor: float | None = None) -> dict:
    return {"tabela": tabela, "checagem": checagem, "resultado": resultado,
            "detalhe": detalhe, "valor": None if valor is None else float(valor)}


def falhas(linhas: list[dict]) -> list[dict]:
    return [x for x in linhas if x["resultado"] == FALHA]


def exigir_sem_falha(linhas: list[dict]) -> None:
    f = falhas(linhas)
    if f:
        raise QualidadeReprovada("; ".join(f"{x['tabela']}.{x['checagem']}: {x['detalhe']}" for x in f))


# ---------------------------------------------------------------- blocos reutilizáveis

def duplicidade(tabela: str, df: pd.DataFrame, chave: list[str] | None, resultado_se_houver: str) -> dict:
    """chave=None: linhas inteiras repetidas (bronze); com chave: repetição da chave."""
    n = int(df.duplicated(subset=chave).sum())
    nome = "duplicidade_" + ("linha" if chave is None else "chave_" + "_".join(chave))
    if n == 0:
        return linha(tabela, nome, OK, "0 repetidas", 0)
    return linha(tabela, nome, resultado_se_houver, f"{n} repetidas", n)


def buracos_diarios(datas, max_dias: int = MAX_DIAS_SEM_DADO_DIARIO) -> list[tuple[date, date, int]]:
    """Intervalos entre datas consecutivas maiores que max_dias (dias corridos)."""
    s = pd.Series(sorted(set(datas)))
    if len(s) < 2:
        return []
    dif = pd.to_datetime(s).diff().dt.days
    return [(s[i - 1], s[i], int(dif[i])) for i in dif.index[1:] if dif[i] > max_dias]


def meses_faltando(datas) -> list[str]:
    """Meses (aaaa-mm) ausentes entre o primeiro e o último mês da série mensal."""
    meses = sorted({(d.year, d.month) for d in datas})
    if not meses:
        return []
    todos = pd.period_range(f"{meses[0][0]}-{meses[0][1]:02d}", f"{meses[-1][0]}-{meses[-1][1]:02d}", freq="M")
    presentes = {f"{a}-{m:02d}" for a, m in meses}
    return [str(p) for p in todos if str(p) not in presentes]


def _resumo_buracos(b: list[tuple[date, date, int]], limite: int = 5) -> str:
    txt = ", ".join(f"{a}→{c} ({d}d)" for a, c, d in b[:limite])
    return txt + (f" e mais {len(b) - limite}" if len(b) > limite else "")


def contagem(tabela: str, df: pd.DataFrame) -> dict:
    n = len(df)
    return linha(tabela, "linhas", OK if n > 0 else FALHA, f"{n} linhas", n)


# ---------------------------------------------------------------- por tabela

def checar_bronze(tabela: str, df: pd.DataFrame) -> list[dict]:
    return [contagem(tabela, df), duplicidade(tabela, df.drop(columns=["ingerido_em"], errors="ignore"), None, AVISO)]


def checar_indicadores(df: pd.DataFrame, hoje: date, data_inicio: date, tabela: str = "silver.indicadores") -> list[dict]:
    out = [contagem(tabela, df), duplicidade(tabela, df, ["indicador", "data"], FALHA)]
    for (ind, per), g in df.groupby(["indicador", "periodicidade"]):
        v = g["valor"]
        limite = MAX_DIAS_SEM_DADO_DIARIO if per == "diaria" else MAX_DIAS_SEM_DADO_MENSAL
        falta = (min(g["data"]) - data_inicio).days
        out.append(linha(tabela, f"{ind}_inicio", AVISO if falta > limite else OK,
                         f"primeiro dado {min(g['data'])}, pedido desde {data_inicio}", falta))
        if per == "diaria":
            n = int((v <= 0).sum())
            out.append(linha(tabela, f"{ind}_zerado_ou_negativo", FALHA if n else OK, f"{n} valores <= 0", n))
            b = buracos_diarios(g["data"])
            out.append(linha(tabela, f"{ind}_buracos", AVISO if b else OK,
                             _resumo_buracos(b) if b else f"nenhum intervalo > {MAX_DIAS_SEM_DADO_DIARIO} dias", len(b)))
            atraso = (hoje - max(g["data"])).days
            out.append(linha(tabela, f"{ind}_atualizacao", AVISO if atraso > MAX_DIAS_ATRASO_DIARIO else OK,
                             f"último dado {max(g['data'])} ({atraso} dias)", atraso))
        else:
            neg, zero = int((v < 0).sum()), int((v == 0).sum())
            out.append(linha(tabela, f"{ind}_negativo", AVISO if neg else OK,
                             f"{neg} meses negativos (deflação é possível)", neg))
            out.append(linha(tabela, f"{ind}_zerado", AVISO if zero else OK, f"{zero} meses = 0", zero))
            m = meses_faltando(g["data"])
            out.append(linha(tabela, f"{ind}_buracos", AVISO if m else OK,
                             ", ".join(m[:10]) if m else "nenhum mês faltando", len(m)))
            atraso = (hoje - max(g["data"])).days
            out.append(linha(tabela, f"{ind}_atualizacao", AVISO if atraso > MAX_DIAS_ATRASO_MENSAL else OK,
                             f"último mês {max(g['data'])} ({atraso} dias)", atraso))
    return out


def checar_tesouro_silver(df: pd.DataFrame, hoje: date, tabela: str = "silver.tesouro_precos_taxas") -> list[dict]:
    out = [contagem(tabela, df), duplicidade(tabela, df, ["tipo_titulo", "vencimento", "data_base"], FALHA)]
    n = int((df["pu_base"] <= 0).sum())
    antes = sorted({d.year for d in df.loc[df["pu_base"] <= 0, "data_base"]})
    out.append(linha(tabela, "pu_base_zerado_ou_negativo", AVISO if n else OK,
                     f"{n} linhas (anos {antes}); a gold só usa o período a partir de data_inicio" if n else "0 linhas", n))
    neg = int(((df["taxa_compra"] < 0) | (df["taxa_venda"] < 0)).sum())
    out.append(linha(tabela, "taxa_negativa", AVISO if neg else OK, f"{neg} linhas com taxa < 0", neg))
    if len(df):
        ultima = max(df["data_base"])
        atraso = (hoje - ultima).days
        out.append(linha(tabela, "atualizacao", AVISO if atraso > MAX_DIAS_ATRASO_DIARIO else OK,
                         f"última data_base {ultima} ({atraso} dias)", atraso))
    return out


def checar_tesouro_historico(df: pd.DataFrame, tabela: str = "gold.tesouro_historico") -> list[dict]:
    out = [contagem(tabela, df), duplicidade(tabela, df, ["titulo", "data_base"], FALHA)]
    n = int((df["pu_base"] <= 0).sum())
    out.append(linha(tabela, "pu_base_zerado_ou_negativo", FALHA if n else OK, f"{n} linhas", n))
    b = buracos_diarios(df["data_base"])
    out.append(linha(tabela, "buracos_data_base", AVISO if b else OK,
                     _resumo_buracos(b) if b else f"nenhum intervalo > {MAX_DIAS_SEM_DADO_DIARIO} dias", len(b)))
    por_titulo = {t: buracos_diarios(g["data_base"]) for t, g in df.groupby("titulo")}
    com = {t: x for t, x in por_titulo.items() if x}
    out.append(linha(tabela, "buracos_por_titulo", AVISO if com else OK,
                     "; ".join(f"{t}: {_resumo_buracos(x, 1)}" for t, x in list(com.items())[:5])
                     if com else f"nenhum título com intervalo > {MAX_DIAS_SEM_DADO_DIARIO} dias", len(com)))
    return out


def checar_tesouro_titulos(df: pd.DataFrame, tabela: str = "gold.tesouro_titulos") -> list[dict]:
    out = [contagem(tabela, df), duplicidade(tabela, df, ["titulo"], FALHA)]
    sem_idx = int((df["indexador"].isna() | (df["indexador"].astype(str).str.strip() == "")).sum())
    out.append(linha(tabela, "indexador_ausente", FALHA if sem_idx else OK, f"{sem_idx} títulos", sem_idx))
    ativos = int(df["ativo"].sum())
    out.append(linha(tabela, "titulos_ativos", OK if ativos else FALHA, f"{ativos} títulos na última data_base", ativos))
    return out


def checar_benchmarks(df: pd.DataFrame, tabela: str = "gold.benchmarks") -> list[dict]:
    out = [contagem(tabela, df), duplicidade(tabela, df, ["benchmark", "data"], FALHA)]
    n = int((df["indice_acumulado"] <= 0).sum())
    out.append(linha(tabela, "indice_zerado_ou_negativo", FALHA if n else OK, f"{n} linhas", n))
    return out


def checar_rentabilidade(df: pd.DataFrame, chave: list[str], tabela: str) -> list[dict]:
    """Nulo só é aceito com motivo_nulo; tabela sem essa coluna (benchmark) não pode ter nulo.
    Tudo nulo, mesmo com motivo, é AVISO. Benchmark indicado e sem rentabilidade é FALHA."""
    out = [contagem(tabela, df), duplicidade(tabela, df, chave, FALHA)]
    nulo = df["rentabilidade"].isna()
    nulos = int(nulo.sum())
    sem_motivo = int((nulo & df["motivo_nulo"].isna()).sum()) if "motivo_nulo" in df else nulos
    resultado = FALHA if sem_motivo else AVISO if nulos and nulos == len(df) else OK
    out.append(linha(tabela, "rentabilidade_nula", resultado,
                     f"{nulos} de {len(df)} nulas, {sem_motivo} sem motivo", nulos))
    if "rentabilidade_benchmark" in df:
        n = int((df["benchmark"].notna() & df["rentabilidade_benchmark"].isna()).sum())
        out.append(linha(tabela, "benchmark_ausente", FALHA if n else OK,
                         f"{n} linhas com benchmark indicado e sem rentabilidade dele", n))
    return out


# ---------------------------------------------------------------- emissores (BCB)

def checar_emissores(df: pd.DataFrame, hoje: date, tabela: str = "silver.emissores") -> list[dict]:
    out = [contagem(tabela, df), duplicidade(tabela, df, ["cnpj_raiz"], FALHA)]
    for seg in ("S1", "S2", "S3", "S4", "S5"):
        n = int((df["emissor_segmento"] == seg).sum())
        out.append(linha(tabela, f"instituicoes_{seg}", OK if n else FALHA, f"{n} instituições", n))
    n = int(df["emissor_segmento"].isna().sum())
    out.append(linha(tabela, "segmento_sem_dado", AVISO if n else OK, f"{n} de {len(df)} sem segmento no BCB", n))
    ultimo = str(df["ano_mes"].max())
    dias = (hoje - date(int(ultimo[:4]), int(ultimo[4:]), 28)).days
    out.append(linha(tabela, "atualizacao", AVISO if dias > MAX_DIAS_ATRASO_CADASTRO_BCB else OK,
                     f"posição {ultimo} ({dias} dias)", dias))
    return out


def checar_ref_emissores(ref: pd.DataFrame, aliases: pd.DataFrame, tabela: str = "gold.ref_emissores") -> list[dict]:
    orfaos = aliases.loc[~aliases["cnpj_raiz"].isin(ref["cnpj_raiz"]), "alias"].tolist()
    return [contagem(tabela, ref), duplicidade(tabela, ref, ["cnpj_raiz"], FALHA),
            linha(tabela, "apelido_fora_do_cadastro", FALHA if orfaos else OK,
                  f"{len(orfaos)} de {len(aliases)} apelidos: {orfaos[:5]}", len(orfaos))]


# ---------------------------------------------------------------- FII (B3 e CVM)

def checar_silver_fii(silver: dict[str, pd.DataFrame], hoje: date, tabela: str = "silver.fii") -> list[dict]:
    df, im = silver["fii"], silver["imoveis"]
    out = [contagem(tabela, df), duplicidade(tabela, df, ["ticker"], FALHA), duplicidade(tabela, df, ["cnpj"], FALHA),
           contagem("silver.fii_imoveis", im), contagem("silver.fii_inquilinos", silver["inquilinos"])]
    fiis = df[df["categoria_b3"] == "FII"]
    for col in ("data_informe_mensal", "data_informe_trimestral", "pct_tijolo", "fiis_na_carteira"):
        n = int(fiis[col].isna().sum())
        out.append(linha(tabela, f"{col}_sem_dado", FALHA if n == len(fiis) else AVISO if n else OK,
                         f"{n} de {len(fiis)} FIIs", n))
    datas = df["data_informe_mensal"].dropna()
    dias = (hoje - max(datas)).days if len(datas) else None
    out.append(linha(tabela, "atualizacao", FALHA if dias is None else AVISO if dias > MAX_DIAS_ATRASO_INFORME_FII else OK,
                     f"último informe mensal há {dias} dias", dias))
    n = int(im["uf"].isna().sum())
    out.append(linha("silver.fii_imoveis", "uf_ilegivel", FALHA if n == len(im) else AVISO if n else OK,
                     f"{n} de {len(im)} imóveis", n))
    return out


def checar_gold_fii(df: pd.DataFrame, tabela: str = "gold.fii") -> list[dict]:
    out = [contagem(tabela, df), duplicidade(tabela, df, ["ticker"], FALHA)]
    for tipo in ("tijolo", "papel", "fundo_de_fundos", "desenvolvimento", "agro", "infraestrutura"):
        n = int((df["tipo_fii"] == tipo).sum())
        out.append(linha(tabela, f"tipo_{tipo}", OK if n else FALHA, f"{n} fundos", n))
    n = int((df["tipo_fii"] == "hibrido").sum())
    out.append(linha(tabela, "tipo_hibrido", OK, f"{n} fundos", n))
    nulos = df[df["tipo_fii"].isna()]
    out.append(linha(tabela, "tipo_sem_dado", AVISO if len(nulos) else OK,
                     f"{len(nulos)} de {len(df)}: {nulos['tipo_motivo'].value_counts().to_dict()}", len(nulos)))
    tijolo = df[df["tipo_fii"] == "tijolo"]
    for col in ("n_imoveis", "n_inquilinos", "n_regioes"):
        n = int(tijolo[col].isna().sum())
        out.append(linha(tabela, f"{col}_sem_dado", FALHA if n == len(tijolo) else AVISO if n else OK,
                         f"{n} de {len(tijolo)} FIIs de tijolo", n))
    return out


def checar_yahoo(simbolos: pd.DataFrame, tabela: str = "bronze.yahoo_simbolos") -> list[dict]:
    out = [contagem(tabela, simbolos), duplicidade(tabela, simbolos, ["simbolo"], FALHA)]
    bm = simbolos[(simbolos["origem"] == "benchmark") & (simbolos["resultado"] != "ok")]
    out.append(linha(tabela, "benchmark_sem_preco", FALHA if len(bm) else OK, f"{bm['chave'].tolist()}", len(bm)))
    fii = simbolos[simbolos["origem"] == "fii"]
    for r in ("nao_encontrado", "sem_pregao", "falha"):
        x = fii[fii["resultado"] == r]
        out.append(linha(tabela, f"fii_{r}", AVISO if len(x) else OK,
                         f"{len(x)} de {len(fii)}; ex.: {x['motivo'].iloc[0] if len(x) else ''}", len(x)))
    return out


def checar_dy_do_gold(fii: pd.DataFrame, tabela: str = "gold.fii") -> list[dict]:
    sem = int((fii["dy_12m"].isna() & fii["dy_motivo_nulo"].isna()).sum())
    alto = int(fii["dy_aviso"].notna().sum())
    return [linha(tabela, "dy_nulo_sem_motivo", FALHA if sem else OK, f"{sem} de {len(fii)}", sem),
            linha(tabela, "dy_com_aviso", AVISO if alto else OK,
                  f"{alto} de {int(fii['dy_12m'].notna().sum())} fundos com DY acima do limite de gold.parametros (D42)", alto)]


def checar_mercado(precos: pd.DataFrame, dy: pd.DataFrame, hoje: date, tolerancia: float,
                   descartados: int = 0) -> list[dict]:
    t = "silver.fii_precos"
    out = [contagem(t, precos), duplicidade(t, precos, ["ticker", "data"], FALHA)]
    n = int((~(precos["fechamento"] > 0)).sum())
    out.append(linha(t, "preco_zerado_ou_negativo", FALHA if n else OK, f"{n} linhas", n))
    out.append(linha(t, "pregoes_com_erro_de_escala", AVISO if descartados else OK,
                     f"{descartados} pregões descartados (D40)", descartados))
    atraso = (hoje - max(precos["data"])).days
    out.append(linha(t, "atualizacao", AVISO if atraso > MAX_DIAS_ATRASO_DIARIO else OK, f"último pregão há {atraso} dias", atraso))
    t = "silver.fii_dy"
    nulo = dy["dy_12m"].isna()
    sem_motivo = int((nulo & dy["motivo_nulo"].isna()).sum())
    out += [contagem(t, dy), duplicidade(t, dy, ["ticker"], FALHA),
            linha(t, "dy_nulo", FALHA if sem_motivo or nulo.all() else AVISO if nulo.any() else OK,
                  f"{int(nulo.sum())} de {len(dy)}: {dy['motivo_nulo'].value_counts().to_dict()}; {sem_motivo} sem motivo", int(nulo.sum()))]
    c = dy[dy["dy_cvm"].notna()]
    perto = int(((c["dy_patrimonial"].astype(float) - c["dy_cvm"].astype(float)).abs() <= tolerancia).sum())
    out.append(linha(t, "dy_igual_ao_da_cvm", OK if len(c) and perto / len(c) >= 0.8 else AVISO,
                     f"{perto} de {len(c)} comparáveis a até {tolerancia:.1%} na base patrimonial", perto))
    return out


# ---------------------------------------------------------------- fundos (CVM)

def checar_fundos_cadastro(df: pd.DataFrame, tabela: str = "silver.fundos_cadastro") -> list[dict]:
    out = [contagem(tabela, df), duplicidade(tabela, df, ["fundo_id"], FALHA)]
    for col in ("classe_fundo", "publico_alvo", "nome_busca"):
        n = int((df[col].isna() | (df[col].astype(str).str.strip() == "")).sum())
        out.append(linha(tabela, f"{col}_ausente", FALHA if n else OK, f"{n} fundos", n))
    for classe in ("renda_fixa", "di", "multimercado", "acoes", "cambial"):
        n = int((df["classe_fundo"] == classe).sum())
        out.append(linha(tabela, f"fundos_{classe}", OK if n else FALHA, f"{n} fundos", n))
    for col in ("eh_fic", "data_constituicao", "liquidez_dias", "cnpj_administrador"):
        n = int(df[col].isna().sum())
        # Alguns sem dado é esperado; todos sem dado é a fonte que mudou.
        out.append(linha(tabela, f"{col}_sem_dado", FALHA if n == len(df) else AVISO if n else OK,
                         f"{n} de {len(df)} fundos", n))
    return out


def estatisticas_informe(df: pd.DataFrame) -> dict:
    """Contagens de um mês de silver.fundos_informe. Os meses não se sobrepõem, então dá para somar."""
    return {"linhas": len(df), "chave_repetida": int(df.duplicated(["fundo_id", "data"]).sum()),
            "cota_invalida": int((~(df["cota"] > 0)).sum()), "pl_invalido": int((~(df["patrimonio"] > 0)).sum()),
            "ultima": max(df["data"]) if len(df) else None}


def checar_informe(por_mes: dict[str, dict], hoje: date, tabela: str = "silver.fundos_informe") -> list[dict]:
    """por_mes: aaaamm -> estatisticas_informe()."""
    vazios = [m for m, e in por_mes.items() if not e["linhas"]]
    soma = {k: sum(e[k] for e in por_mes.values()) for k in ("linhas", "chave_repetida", "cota_invalida", "pl_invalido")}
    ultima = max((e["ultima"] for e in por_mes.values() if e["ultima"]), default=None)
    atraso = (hoje - ultima).days if ultima else None
    return [
        linha(tabela, "linhas", OK if soma["linhas"] else FALHA, f"{soma['linhas']} linhas", soma["linhas"]),
        linha(tabela, "meses_vazios", FALHA if vazios or not por_mes else OK,
              f"{len(por_mes)} meses, vazios: {vazios}", len(vazios)),
        linha(tabela, "duplicidade_chave_fundo_id_data", FALHA if soma["chave_repetida"] else OK,
              f"{soma['chave_repetida']} repetidas", soma["chave_repetida"]),
        linha(tabela, "cota_zerada_ou_negativa", AVISO if soma["cota_invalida"] else OK,
              f"{soma['cota_invalida']} linhas; não entram na gold", soma["cota_invalida"]),
        linha(tabela, "patrimonio_zerado_ou_negativo", AVISO if soma["pl_invalido"] else OK,
              f"{soma['pl_invalido']} linhas", soma["pl_invalido"]),
        linha(tabela, "atualizacao", FALHA if ultima is None else AVISO if atraso > MAX_DIAS_ATRASO_DIARIO else OK,
              f"última data {ultima} ({atraso} dias)", atraso),
    ]


def checar_fundos_historico(e: dict, tabela: str = "gold.fundos_historico") -> list[dict]:
    """e: {linhas, chave_repetida, cota_invalida, fundos, fundos_com_buraco}, calculado em SQL no notebook."""
    return [
        linha(tabela, "linhas", OK if e["linhas"] else FALHA, f"{e['linhas']} linhas", e["linhas"]),
        linha(tabela, "duplicidade_chave_fundo_id_data", FALHA if e["chave_repetida"] else OK,
              f"{e['chave_repetida']} repetidas", e["chave_repetida"]),
        linha(tabela, "cota_zerada_ou_negativa", FALHA if e["cota_invalida"] else OK,
              f"{e['cota_invalida']} linhas", e["cota_invalida"]),
        linha(tabela, "buracos_por_fundo", AVISO if e["fundos_com_buraco"] else OK,
              f"{e['fundos_com_buraco']} de {e['fundos']} fundos com intervalo > {MAX_DIAS_SEM_DADO_DIARIO} dias",
              e["fundos_com_buraco"]),
    ]


def checar_fundos_gold(df: pd.DataFrame, rentab: pd.DataFrame, tabela: str = "gold.fundos") -> list[dict]:
    out = [contagem(tabela, df), duplicidade(tabela, df, ["fundo_id"], FALHA)]
    sem = int(df["data_ref"].isna().sum())
    out.append(linha(tabela, "sem_cotas", FALHA if sem == len(df) else AVISO if sem else OK,
                     f"{sem} de {len(df)} fundos sem cota válida no período", sem))
    for col in ("emissor_segmento", "gestor_segmento"):
        n = int(df[col].isna().sum())
        out.append(linha(tabela, f"{col}_sem_dado", FALHA if n == len(df) else AVISO if n else OK,
                         f"{n} de {len(df)} fundos", n))
    n = int((pd.to_numeric(df["historico_anos"]) < 0).sum())
    out.append(linha(tabela, "historico_negativo", FALHA if n else OK, f"{n} fundos", n))
    for motivo in ("salto_de_cota", "cota_desatualizada", "buraco_no_inicio_da_janela"):
        n = int(rentab.loc[rentab["motivo_nulo"] == motivo, "fundo_id"].nunique())
        out.append(linha("gold.fundos_rentabilidade", motivo, AVISO if n else OK,
                         f"{n} fundos com rentabilidade nula por isso", n))
    return out
