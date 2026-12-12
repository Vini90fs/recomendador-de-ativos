"""Emissores: cadastro de instituições do Banco Central (IF.data) -> segmento prudencial. Puro (sem Spark).

Fonte: API Olinda do BCB, serviço IFDATA, recurso IfDataCadastro, uma posição por trimestre. O segmento
(S1 a S5) vem sempre do BCB; o seed de apelidos só liga um nome comercial a um CNPJ. decisoes.md D27 e D36."""
from __future__ import annotations

import json
from datetime import date

import pandas as pd

from etl.lib.fontes import FonteIndisponivel
from etl.lib.transforma import FormatoInesperado
from src.texto import normalizar

URL_CADASTRO = ("https://olinda.bcb.gov.br/olinda/servico/IFDATA/versao/v1/odata/"
                "IfDataCadastro(AnoMes=@AnoMes)?@AnoMes={ano_mes}&$format=json")
# O BCB publica cada trimestre com alguns meses de atraso: procura do mais novo para trás.
TRIMESTRES_PROCURADOS = 5

COLUNAS = {"CodInst": "cnpj_raiz", "Data": "ano_mes", "NomeInstituicao": "nome", "SegmentoTb": "tipo_instituicao",
           "Sr": "segmento", "CodConglomeradoPrudencial": "cod_conglomerado", "Situacao": "situacao"}
SITUACAO_ATIVA = "A"
SEGMENTOS = {"S1", "S2", "S3", "S4", "S5"}


def trimestres(hoje: date, n: int = TRIMESTRES_PROCURADOS) -> list[str]:
    """Os n últimos trimestres já encerrados, do mais novo para o mais antigo: ["202609", "202606", ...]."""
    ano, tri = hoje.year, (hoje.month - 1) // 3  # trimestres encerrados neste ano
    saida = []
    for _ in range(n):
        if tri == 0:
            ano, tri = ano - 1, 4
        saida.append(f"{ano}{tri * 3:02d}")
        tri -= 1
    return saida


def ler_cadastro(conteudo: bytes) -> pd.DataFrame:
    """JSON da API -> colunas usadas, como texto. Trimestre não publicado vem como lista vazia: 0 linhas."""
    try:
        linhas = json.loads(conteudo)["value"]
    except (ValueError, KeyError, TypeError) as e:
        raise FormatoInesperado(f"IfDataCadastro: resposta sem a lista 'value' ({type(e).__name__})") from e
    if not isinstance(linhas, list):
        raise FormatoInesperado("IfDataCadastro: 'value' não é lista")
    if not linhas:
        return pd.DataFrame(columns=list(COLUNAS.values()), dtype=object)
    df = pd.DataFrame(linhas)
    faltam = sorted(set(COLUNAS) - set(df.columns))
    if faltam:
        raise FormatoInesperado(f"IfDataCadastro sem as colunas {faltam}")
    df = df[list(COLUNAS)].rename(columns=COLUNAS).astype(object)
    return df.where(df.notna(), None)


def baixar_cadastro(baixar, hoje: date) -> tuple[pd.DataFrame, str]:
    """(cadastro do trimestre mais recente publicado, url). Nenhum publicado: FonteIndisponivel."""
    procurados = trimestres(hoje)
    for ano_mes in procurados:
        url = URL_CADASTRO.format(ano_mes=ano_mes)
        df = ler_cadastro(baixar(url))
        if len(df):
            return df, url
    raise FonteIndisponivel(f"IfDataCadastro vazio nos trimestres {procurados}")


def silver_emissores(bronze: pd.DataFrame) -> pd.DataFrame:
    """Instituições ativas, uma por CNPJ raiz, com o segmento do BCB (nulo quando o BCB não informa)."""
    b = bronze[bronze["situacao"] == SITUACAO_ATIVA]
    if b.empty:
        raise FormatoInesperado("IfDataCadastro: nenhuma instituição ativa; os valores de Situacao mudaram")
    ruins = sorted(set(b.loc[~b["cnpj_raiz"].astype(str).str.fullmatch(r"\d{8}"), "cnpj_raiz"].astype(str)))
    if ruins:
        raise FormatoInesperado(f"IfDataCadastro: CNPJ raiz fora do formato {ruins[:5]}")
    novos = sorted(set(b["segmento"].dropna()) - SEGMENTOS)
    if novos:
        raise FormatoInesperado(f"IfDataCadastro: segmento desconhecido {novos}")
    return pd.DataFrame({
        "cnpj_raiz": b["cnpj_raiz"], "nome": b["nome"].str.split().str.join(" "),
        "nome_busca": b["nome"].map(normalizar), "emissor_segmento": b["segmento"],
        "tipo_instituicao": b["tipo_instituicao"], "cod_conglomerado": b["cod_conglomerado"], "ano_mes": b["ano_mes"],
    }).sort_values("cnpj_raiz").reset_index(drop=True)


def ler_aliases(caminho_ou_buffer) -> pd.DataFrame:
    """etl/seeds/ref_emissores_aliases.csv (linhas com # são o cabeçalho de fonte)."""
    ref = pd.read_csv(caminho_ou_buffer, comment="#", dtype=str, keep_default_na=False)
    if list(ref.columns) != ["alias", "cnpj_raiz"]:
        raise FormatoInesperado(f"colunas de ref_emissores_aliases: {list(ref.columns)}")
    if (ref["alias"] == "").any() or ref["alias"].duplicated().any() or (ref["alias"] != ref["alias"].map(normalizar)).any():
        raise FormatoInesperado("ref_emissores_aliases: apelido repetido, vazio ou não normalizado")
    if not ref["cnpj_raiz"].str.fullmatch(r"\d{8}").all():
        raise FormatoInesperado("ref_emissores_aliases: cnpj_raiz precisa de 8 dígitos")
    return ref


def gold_ref_emissores(silver: pd.DataFrame, aliases: pd.DataFrame) -> pd.DataFrame:
    """silver + coluna aliases (apelidos separados por |, nulo sem apelido)."""
    por_cnpj = aliases.sort_values("alias").groupby("cnpj_raiz")["alias"].agg("|".join)
    g = silver.copy()
    g["aliases"] = g["cnpj_raiz"].map(por_cnpj).astype(object)
    g["aliases"] = g["aliases"].where(g["aliases"].notna(), None)
    return g[["cnpj_raiz", "nome", "nome_busca", "aliases", "emissor_segmento", "tipo_instituicao",
              "cod_conglomerado", "ano_mes"]]


def segmento_por_cnpj(cnpjs: pd.Series, silver: pd.DataFrame) -> pd.Series:
    """Segmento pelos 8 primeiros dígitos do CNPJ; None quando o CNPJ falta ou não está no cadastro."""
    mapa = silver.set_index("cnpj_raiz")["emissor_segmento"]
    s = cnpjs.map(lambda c: mapa.get(c[:8]) if isinstance(c, str) else None).astype(object)
    return s.where(s.notna(), None)
