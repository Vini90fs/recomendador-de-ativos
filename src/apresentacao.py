"""Da saída da análise ao que a tela mostra: textos, tabela de fundamentos e séries do gráfico. Puro, sem Streamlit.

Nada aqui decide ou altera veredito. Dado ausente aparece como "não informado" ou com o motivo, nunca estimado."""
from __future__ import annotations

import html
import re

import pandas as pd

from src.limites import MAX_DIAS_SEM_NEGOCIO, MAX_SALTO_COTA

NAO_INFORMADO = "não informado"

ROTULOS = {
    "classe": "Classe", "tipo": "Produto", "emissor": "Emissor", "emissor_segmento": "Segmento do emissor (BCB)",
    "gestor_segmento": "Segmento do gestor (BCB)", "indexador": "Indexador", "taxa": "Taxa",
    "percentual_cdi": "Percentual do CDI", "vencimento_ano": "Ano de vencimento", "vencido": "Vencido",
    "liquidez_dias": "Liquidez", "isento_ir": "Isento de IR", "setor": "Setor", "tipo_fii": "Tipo do FII",
    "n_imoveis": "Imóveis", "n_inquilinos": "Inquilinos", "n_regioes": "Estados", "historico_anos": "Anos de histórico",
    "classe_fundo": "Classe do fundo", "eh_fic": "Investe por meio de outros fundos (FIC)",
    "eh_credito_privado": "Crédito privado (pelo nome)", "publico_alvo": "Público-alvo",
    "rentab_vs_cdi_12m": "Rentabilidade em 12 meses, em % do CDI", "prazo_objetivo_anos": "Prazo do objetivo (anos)",
    "perfil_investidor": "Perfil do investidor",
}
NOMES = {
    "renda_fixa_bancaria": "Renda fixa bancária", "tesouro": "Tesouro Direto", "credito_privado": "Crédito privado",
    "fundo": "Fundo de investimento", "fii": "Fundo imobiliário (FII)", "acao": "Ação", "poupanca": "Poupança",
    "estruturado": "Produto estruturado", "previdencia": "Previdência", "dolar": "Dólar", "cdi": "CDI", "ipca": "IPCA",
    "selic": "Selic", "igpm": "IGP-M", "prefixado": "Prefixado", "renda_fixa": "Renda fixa", "di": "DI",
    "acoes": "Ações", "publico_geral": "Público geral", "fundo_de_fundos": "Fundo de fundos", "hibrido": "Híbrido",
    "rende_facil": "Rende fácil",
}
SIGLAS = {"cdb", "lci", "lca", "rdb", "lc", "lig", "coe", "cri", "cra", "etf", "bdr", "fic", "pgbl", "vgbl"}
BENCHMARKS = {"ifix_proxy": "ETF que replica o IFIX", "cdi": "CDI", "ipca": "IPCA"}
MOTIVOS = {
    "sem_historico_de_preco": "sem histórico de preço na base",
    "sem_negocio_recente": f"sem negócio na bolsa nos últimos {MAX_DIAS_SEM_NEGOCIO} dias",
    "historico_insuficiente": "o histórico na base é mais curto que esta janela",
    "sem_negocio_no_inicio_da_janela": "sem negócio na bolsa perto do início da janela",
    "salto_de_preco": f"o preço tem um salto de mais de {MAX_SALTO_COTA:.0%} num dia, que pode ser erro da fonte",
    "provento_atipico": "houve um pagamento muito alto em relação ao preço, provável devolução de capital",
    "buraco_no_inicio_da_janela": "faltam cotas perto do início da janela",
    "cota_desatualizada": "o fundo parou de informar a cota",
    "salto_de_cota": f"a cota tem um salto de mais de {MAX_SALTO_COTA:.0%} num dia, que pode ser erro da fonte",
    "sem_cotas": "a CVM não tem cotas deste fundo no período",
    "paga_cupom": "o título paga juros semestrais, e a variação do preço sozinha não mede o retorno",
    "menos_de_12_meses": "o fundo tem menos de 12 meses de histórico de preço",
    "sem_provento_na_fonte": "a fonte não registra proventos nos últimos 12 meses",
}
TIPO_MOTIVOS = {
    "categoria_b3": "categoria do cadastro da B3", "composicao_do_ativo": "composição da carteira no informe da CVM",
    "ativo_fora_dos_grupos": "a carteira não se encaixa em nenhum tipo",
    "cotas_de_poucos_fiis": "a carteira é quase toda de cotas de poucos FIIs", "sem_dados_cvm": "sem informe na CVM",
    "nenhum_grupo_predomina": "nenhum tipo de ativo predomina",
    "maioria_rural_sem_fiagro": "a maioria dos imóveis parece rural",
}


# --------------------------------------------------------------------------- formatação

def numero(v, casas: int = 0) -> str:
    return f"{v:,.{casas}f}".translate(str.maketrans(",.", ".,"))


def pct(v, casas: int = 1) -> str:
    return NAO_INFORMADO if v is None else f"{numero(v * 100, casas)}%"


def reais(v, casas: int = 2) -> str:
    return NAO_INFORMADO if v is None else f"R$ {numero(v, casas)}"


def data(v) -> str:
    return NAO_INFORMADO if v is None else f"{v:%d/%m/%Y}"


def inteiro(v) -> str:
    return NAO_INFORMADO if v is None else numero(v)


def nome(v) -> str:
    """Valor do contrato (minúsculo, sem acento) como a pessoa lê."""
    if v is None:
        return NAO_INFORMADO
    v = str(v)
    return NOMES.get(v.lower()) or (v.upper() if v.lower() in SIGLAS else v.replace("_", " ").capitalize())


def sim_nao(v) -> str:
    return NAO_INFORMADO if v is None else "Sim" if v else "Não"


def motivo(chave) -> str:
    return MOTIVOS.get(chave) or (str(chave).replace("_", " ") if chave else "motivo não informado pela base")


def liquidez(dias, tipo_dia=None) -> str:
    if dias is None:
        return NAO_INFORMADO
    unidade = {"uteis": " (dias úteis)", "corridos": " (dias corridos)"}.get(tipo_dia, "") if dias else ""
    return f"D+{numero(dias)}{unidade}"


def taxa(c: dict) -> str:
    indexador, percentual, juros = c.get("indexador"), c.get("percentual_cdi"), c.get("taxa")
    if percentual is not None:
        return f"{pct(percentual, 1)} do CDI"
    if juros is None:
        return NAO_INFORMADO
    return f"{pct(juros, 2)} ao ano" if indexador in (None, "prefixado") else f"{nome(indexador)} + {pct(juros, 2)} ao ano"


def _ir(c: dict) -> str:
    if c.get("isento_ir"):
        return "Isento"
    if c.get("aliquota_ir") is None:
        return "Tributado; alíquota depende do prazo" if c.get("isento_ir") is False else NAO_INFORMADO
    return f"{pct(c['aliquota_ir'])} (prazo contado como {numero(c['anos_ate_vencimento'])} ano(s))"


def escapar(texto) -> str:
    """Texto que veio do usuário ou da base, para entrar em Markdown sem virar link, fórmula ou título."""
    return re.sub(r"([\\`*_{}\[\]()<>#$~|!:])", r"\\\1", str(texto))


def escapar_html(texto) -> str:
    """Nome que entra na legenda do gráfico, que interpreta HTML. Cortado para caber."""
    texto = str(texto)
    return html.escape(texto if len(texto) <= 45 else texto[:44] + "…")


# --------------------------------------------------------------------------- fundamentos

def lidas(c: dict) -> list[tuple[str, str]]:
    """Características conhecidas, com rótulo. Serve a qualquer classe."""
    formatos = {"taxa": lambda v: taxa({"taxa": v, "indexador": c.get("indexador")}), "percentual_cdi": pct,
                "rentab_vs_cdi_12m": pct, "liquidez_dias": liquidez, "vencimento_ano": str, "emissor": str, "setor": str,
                "emissor_segmento": str, "gestor_segmento": str}

    def valor(k, v):
        if k in formatos:
            return formatos[k](v)
        return sim_nao(v) if isinstance(v, bool) else numero(v, 0 if float(v).is_integer() else 1) if isinstance(v, (int, float)) else nome(v)
    return [(rotulo, valor(k, c[k])) for k, rotulo in ROTULOS.items() if c.get(k) is not None]


def _renda_fixa(c, d, r):
    posicao = (d or {}).get("ano_mes")
    return [("Produto", nome(c.get("tipo") or c.get("classe"))), ("Emissor", c.get("emissor") or NAO_INFORMADO),
            ("Segmento do emissor (BCB)", c.get("emissor_segmento") or NAO_INFORMADO),
            ("Indexador", nome(c.get("indexador"))), ("Taxa", taxa(c)),
            ("Vencimento", data(r["vencimento"]) if r.get("vencimento") else str(c.get("vencimento_ano") or NAO_INFORMADO)),
            ("Liquidez", liquidez(c.get("liquidez_dias"))), ("Imposto de renda", _ir(c)),
            *([("Posição do cadastro do BCB", f"{posicao[4:]}/{posicao[:4]}")] if posicao else [])]


def _tesouro(c, d, r):
    if not d:  # fora da base: só o que é da classe ou veio do texto. O emissor de todo título público é o mesmo.
        return [("Título", r.get("nome") or NAO_INFORMADO), ("Emissor", "Tesouro Nacional"),
                *(x for x in _renda_fixa(c, d, r) if x[0] not in ("Produto", "Emissor", "Segmento do emissor (BCB)", "Liquidez"))]
    return [("Título", d.get("titulo") or d["tipo_titulo"]), ("Emissor", d.get("emissor") or NAO_INFORMADO),
            ("Indexador", nome(d.get("indexador"))),
            ("Vencimento", data(d["vencimento"])), ("Taxa de compra", taxa({**d, "taxa": d.get("taxa_compra")})),
            ("Preço de compra", reais(d.get("pu_compra"))), ("Preço de venda", reais(d.get("pu_venda"))),
            ("Paga juros semestrais", sim_nao(d.get("paga_cupom"))), ("Imposto de renda", _ir(c)),
            ("Data dos preços", data(d.get("data_ref")))]


def _fundo(c, d, r):
    if not d:
        return lidas(c)
    origem = " (classificado pela denominação)" if d.get("classe_fundo_origem") == "denominacao" else ""
    fechado = {"fechado": "Fechado: não aceita resgate antes do prazo do fundo", "aberto": "Aberto"}

    def instituicao(nome_, segmento):
        return f"{d.get(nome_) or NAO_INFORMADO} ({d.get(segmento) or 'sem segmento no BCB'})"
    return [("Fundo", d["nome"]), ("CNPJ", d.get("cnpj") or NAO_INFORMADO), ("Classe", nome(d.get("classe_fundo")) + origem),
            ("Investe por meio de outros fundos (FIC)", sim_nao(d.get("eh_fic"))),
            ("Crédito privado (pelo nome)", sim_nao(c.get("eh_credito_privado"))),
            ("Público-alvo", nome(d.get("publico_alvo"))), ("Condomínio", fechado.get(d.get("condominio"), NAO_INFORMADO)),
            ("Administrador", instituicao("administrador", "emissor_segmento")),
            ("Gestor", instituicao("gestor", "gestor_segmento")),
            ("Prazo de resgate", liquidez(d.get("liquidez_dias"), d.get("liquidez_tipo_dia"))),
            ("Data do extrato do prazo de resgate", data(d.get("data_extrato"))),
            ("Anos de histórico", NAO_INFORMADO if d.get("historico_anos") is None else numero(d["historico_anos"], 1)),
            ("Rentabilidade em 12 meses, em % do CDI", pct(d.get("rentab_vs_cdi_12m"))),
            ("Patrimônio", reais(d.get("patrimonio"), 0)), ("Cotistas", inteiro(d.get("cotistas"))),
            ("Data da cota", data(d.get("data_ref")))]


def _fii(c, d, r):
    if not d:
        return lidas(c)
    composicao = [(r_, d.get(k)) for r_, k in (("imóveis prontos", "pct_tijolo"), ("papéis", "pct_papel"),
                                               ("desenvolvimento", "pct_desenvolvimento"), ("cotas de FIIs", "pct_cotas_fii"))]
    partes = ", ".join(f"{pct(v, 0)} em {r_}" for r_, v in composicao if v and v >= 0.005)
    como = TIPO_MOTIVOS.get(d.get("tipo_motivo"))
    return [("Fundo", d["nome"]), ("Código", d["ticker"]),
            ("Tipo", nome(d.get("tipo_fii")) + (f" ({como})" if como else "")), ("Carteira", partes or NAO_INFORMADO),
            ("Imóveis", inteiro(d.get("n_imoveis"))), ("Inquilinos (aproximado)", inteiro(d.get("n_inquilinos"))),
            ("Estados", inteiro(d.get("n_regioes"))), ("Vacância", pct(d.get("vacancia"))),
            ("Preço da cota", reais(d.get("preco"))), ("Valor patrimonial da cota", reais(d.get("valor_patrimonial_cota"))),
            ("Patrimônio", reais(d.get("patrimonio"), 0)), ("Cotistas", inteiro(d.get("cotistas"))),
            ("Público-alvo", nome(d.get("publico_alvo"))), ("Administrador", d.get("administrador") or NAO_INFORMADO),
            ("Data do último negócio", data(d.get("data_ultimo_negocio"))),
            ("Informe mensal da CVM", data(d.get("data_informe_mensal"))),
            ("Informe trimestral da CVM (imóveis)", data(d.get("data_informe_trimestral")))]


POR_CLASSE = {"renda_fixa_bancaria": _renda_fixa, "credito_privado": _renda_fixa, "tesouro": _tesouro, "fundo": _fundo, "fii": _fii}


def fundamentos(r: dict) -> list[tuple[str, str]]:
    """Linhas (rótulo, valor) da tabela, conforme a classe."""
    c = (r.get("avaliacao") or r)["caracteristicas"]
    montar = POR_CLASSE.get(c.get("classe"))
    return montar(c, r.get("dados"), r) if montar else lidas(c)


def equivalente(c: dict) -> dict | None:
    """Equivalente bruto do isento, como o motor calculou, e a explicação do prazo usado. None se não se aplica."""
    if c.get("percentual_cdi_bruto_equiv") is None or c.get("vencido"):
        return None
    if c.get("aliquota_ir_suposta"):
        prazo = f"Sem vencimento informado, supus a alíquota de {pct(c['aliquota_ir'])}."
    else:
        prazo = (f"Alíquota de {pct(c['aliquota_ir'])}, para um prazo de {numero(c['anos_ate_vencimento'])} ano(s). O prazo é a "
                 "diferença entre o ano do vencimento e o ano atual, sem contar dias.")
    return {"bruto": c["percentual_cdi_bruto_equiv"], "isento": c["percentual_cdi"], "prazo": prazo}


# --------------------------------------------------------------------------- gráfico

def _retorno(p: pd.DataFrame) -> pd.Series:
    return p["valor"] / p["valor"].iloc[0] - 1


def series(h: dict, inicio, fim) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(ativo, benchmark) com data e retorno acumulado desde `inicio`. Benchmark vazio quando não cobre o início."""
    inicio, fim = pd.Timestamp(inicio), pd.Timestamp(fim)
    vazio = pd.DataFrame(columns=["data", "retorno"])
    p = h["pontos"]
    p = p[(p["data"] >= inicio) & (p["data"] <= fim)]
    ativo = p.assign(retorno=_retorno(p))[["data", "retorno"]] if len(p) else vazio
    b = h["pontos_benchmark"]
    if b.empty:
        return ativo, vazio
    if b["periodicidade"].iloc[0] == "mensal":  # a data é o dia 1, mas o índice só vale no fim do mês
        b = b.assign(data=b["data"] + pd.offsets.MonthEnd(0))
    antes = b[b["data"] <= inicio].tail(1)
    if antes.empty:
        return ativo, vazio
    b = pd.concat([antes.assign(data=inicio), b[(b["data"] > inicio) & (b["data"] <= fim)]])
    return ativo, b.assign(retorno=_retorno(b))[["data", "retorno"]]


def periodos(h: dict) -> dict[str, tuple]:
    """Períodos que o gráfico pode mostrar: as janelas calculadas no ETL ou, se o ativo é novo, desde o começo."""
    prontos = {f"{j['janela_meses']} meses": (j["data_inicio"], j["data_ref"])
               for j in h["janelas"] if j.get("rentabilidade") is not None}
    p = h["pontos"]
    if not prontos and len(p) > 1 and {j["motivo_nulo"] for j in h["janelas"]} == {"historico_insuficiente"}:
        if p["valor"].pct_change().abs().max() <= MAX_SALTO_COTA:
            prontos[f"Desde {p['data'].iloc[0]:%d/%m/%Y}"] = (p["data"].iloc[0], p["data"].iloc[-1])
    return prontos


def tabela_janelas(h: dict) -> list[dict]:
    """Uma linha por janela de 12, 24 e 36 meses. Janela nula aparece com o motivo."""
    rotulo = BENCHMARKS.get(h["benchmark"], "Benchmark")
    if h["benchmark"] == "ipca":  # o período da linha é o do título; o IPCA só existe por mês inteiro
        rotulo += " (meses cheios)"
    linhas = []
    for j in h["janelas"]:
        tem = j.get("rentabilidade") is not None
        linha = {"Janela": f"{j['janela_meses']} meses", "Ativo": pct(j["rentabilidade"], 1) if tem else "sem cálculo",
                 rotulo: pct(j["rentabilidade_benchmark"], 1) if tem and j.get("rentabilidade_benchmark") is not None else "—"}
        if "pct_benchmark" in j:
            linha["% do CDI"] = pct(j["pct_benchmark"], 1) if tem and j.get("pct_benchmark") is not None else "—"
        linha["Período ou motivo"] = (f"{data(j['data_inicio'])} a {data(j['data_ref'])}" if tem
                                      else motivo(j.get("motivo_nulo")).capitalize())
        linhas.append(linha)
    return linhas
