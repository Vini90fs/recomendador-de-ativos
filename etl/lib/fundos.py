"""Transformações puras (pandas) do ETL de fundos da CVM. Sem Spark e sem rede.

Fontes (dados.cvm.gov.br): registro de fundo/classe/subclasse (RCVM 175), extrato das informações do fundo
(prazo de resgate) e informe diário (cota, patrimônio, cotistas). Decisões em docs/decisoes.md, D21 a D27."""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date, timedelta

import numpy as np
import pandas as pd

from etl.lib import dq
from etl.lib.emissores import segmento_por_cnpj
from etl.lib.transforma import JANELAS_MESES, TOLERANCIA_INICIO_DIAS, FormatoInesperado, _inicio_alvo
from src.texto import normalizar, termos

URL_REGISTRO = "https://dados.cvm.gov.br/dados/FI/CAD/DADOS/registro_fundo_classe.zip"
URL_EXTRATO = "https://dados.cvm.gov.br/dados/FI/DOC/EXTRATO/DADOS/extrato_fi.csv"
URL_INFORME = "https://dados.cvm.gov.br/dados/FI/DOC/INF_DIARIO/DADOS/inf_diario_fi_{mes}.zip"

# Janela de 36 meses + mês corrente + 1 de folga, para haver cota no início da janela mais longa.
MESES_INFORME = max(JANELAS_MESES) + 2
# Nos primeiros dias do mês o arquivo do mês corrente pode ainda não existir.
DIAS_ATE_PUBLICAR = 5

# Filtro do universo (decisoes.md D21): valores da CVM depois de normalizados.
TIPO_CLASSE_FIF = "CLASSES DE COTAS DE FUNDOS FIF"
SITUACAO_ATIVA = "EM FUNCIONAMENTO NORMAL"
PUBLICOS = {"PUBLICO GERAL": "publico_geral", "QUALIFICADO": "qualificado"}
CLASSES = {"RENDA FIXA": "renda_fixa", "MULTIMERCADO": "multimercado", "ACOES": "acoes", "CAMBIAL": "cambial"}
# Valores que a CVM usa hoje nestas colunas, normalizados. Vazio é dado ausente; qualquer outro é formato novo.
VALORES_CONHECIDOS = {"publico_alvo": {*PUBLICOS, "PROFISSIONAL"}, "exclusivo": {"S", "N"}, "classe_cotas": {"S", "N"},
                      "forma_condominio": {"ABERTO", "FECHADO"}}

COLUNAS_FUNDO = ["ID_Registro_Fundo", "CNPJ_Fundo", "Data_Constituicao", "Situacao", "CNPJ_Administrador",
                 "Administrador", "Tipo_Pessoa_Gestor", "CPF_CNPJ_Gestor", "Gestor"]
COLUNAS_CLASSE = ["ID_Registro_Fundo", "ID_Registro_Classe", "CNPJ_Classe", "Data_Registro", "Data_Constituicao",
                  "Tipo_Classe", "Denominacao_Social", "Situacao", "Classificacao", "Indicador_Desempenho",
                  "Classe_Cotas", "Classificacao_Anbima", "Forma_Condominio", "Exclusivo", "Publico_Alvo"]
COLUNAS_SUBCLASSE = ["ID_Registro_Classe", "ID_Subclasse", "Denominacao_Social", "Situacao", "Forma_Condominio",
                     "Exclusivo", "Publico_Alvo"]
COLUNAS_EXTRATO = ["CNPJ_FUNDO_CLASSE", "DT_COMPTC", "QT_DIA_CONVERSAO_COTA", "QT_DIA_RESGATE_COTAS",
                   "QT_DIA_PAGTO_RESGATE", "TP_DIA_PAGTO_RESGATE"]
# O informe antigo identifica o fundo; depois da RCVM 175, a classe (e a subclasse).
INFORME_ANTIGO = {"TP_FUNDO": "TP_FUNDO_CLASSE", "CNPJ_FUNDO": "CNPJ_FUNDO_CLASSE"}
# Começo de TP_FUNDO_CLASSE (normalizado) no registro por classe, "CLASSES - FIF"; o registro antigo é "FI".
# Quando os dois vêm no mesmo dia, fica o da classe (decisoes.md D25).
PREFIXO_TIPO_PREFERIDO = "CLASSE"
COLUNAS_INFORME = ["TP_FUNDO_CLASSE", "CNPJ_FUNDO_CLASSE", "ID_SUBCLASSE", "DT_COMPTC", "VL_QUOTA", "VL_PATRIM_LIQ", "NR_COTST"]


# ---------------------------------------------------------------- leitura das fontes

def meses_informe(hoje: date, n: int = MESES_INFORME) -> list[str]:
    """Os n meses (aaaamm) de informe a baixar, do mais antigo ao mais novo."""
    ultimo = pd.Period(hoje - timedelta(days=DIAS_ATE_PUBLICAR), freq="M")
    return [(ultimo - i).strftime("%Y%m") for i in range(n - 1, -1, -1)]


def abrir_zip(conteudo: bytes, nome: str) -> dict[str, bytes]:
    try:
        with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
            return {i: z.read(i) for i in z.namelist()}
    except zipfile.BadZipFile as e:
        raise FormatoInesperado(f"{nome}: não é um zip válido ({conteudo[:60]!r})") from e


def ler_csv_cvm(conteudo: bytes, colunas: list[str], nome: str, renomear: dict | None = None,
                opcionais: tuple[str, ...] = ()) -> pd.DataFrame:
    """CSV da CVM (latin-1, ';', sem aspas) -> só `colunas`, tudo texto, nomes em minúsculas.
    Coluna ausente (fora das opcionais, que ficam vazias) ou arquivo sem linhas: FormatoInesperado."""
    cab = conteudo.split(b"\n", 1)[0].decode("latin-1").strip().split(";")
    renomear = renomear or {}
    presentes = [renomear.get(c, c) for c in cab]
    faltam = [c for c in colunas if c not in presentes and c not in opcionais]
    if faltam:
        raise FormatoInesperado(f"{nome}: colunas ausentes {faltam}; cabeçalho: {cab[:40]}")
    try:
        df = pd.read_csv(io.BytesIO(conteudo), sep=";", encoding="latin-1", dtype=str, quoting=3,
                         keep_default_na=False, usecols=[c for c in cab if renomear.get(c, c) in colunas])
    except ValueError as e:  # inclui pandas.errors.ParserError
        raise FormatoInesperado(f"{nome}: CSV ilegível ({e})") from e
    if df.empty:
        raise FormatoInesperado(f"{nome}: sem linhas")
    df = df.rename(columns=renomear)
    for c in opcionais:
        if c not in df:
            df[c] = ""
    return df[colunas].rename(columns=str.lower)


def ler_registro(conteudo_zip: bytes) -> dict[str, pd.DataFrame]:
    arquivos = abrir_zip(conteudo_zip, "registro_fundo_classe.zip")
    saida = {}
    for nome, colunas in (("registro_fundo", COLUNAS_FUNDO), ("registro_classe", COLUNAS_CLASSE),
                          ("registro_subclasse", COLUNAS_SUBCLASSE)):
        if f"{nome}.csv" not in arquivos:
            raise FormatoInesperado(f"registro_fundo_classe.zip sem {nome}.csv: {sorted(arquivos)}")
        saida[nome] = ler_csv_cvm(arquivos[f"{nome}.csv"], colunas, nome)
    return saida


def so_digitos(s: pd.Series) -> pd.Series:
    return s.fillna("").astype(str).str.replace(r"\D", "", regex=True)


def ler_informe(conteudo_zip: bytes, mes: str, cnpjs: set[str]) -> pd.DataFrame:
    """Informe de um mês, só dos CNPJs do universo, valores como vieram. Data fora do mês ou nenhum
    fundo do universo: FormatoInesperado."""
    arquivos = abrir_zip(conteudo_zip, f"informe {mes}")
    if len(arquivos) != 1:
        raise FormatoInesperado(f"informe {mes}: esperado 1 arquivo no zip, veio {sorted(arquivos)}")
    df = ler_csv_cvm(next(iter(arquivos.values())), COLUNAS_INFORME, f"informe {mes}", INFORME_ANTIGO,
                     opcionais=("ID_SUBCLASSE",))
    if not (df["dt_comptc"].str[:7] == f"{mes[:4]}-{mes[4:]}").all():
        raise FormatoInesperado(f"informe {mes}: há datas fora do mês")
    df = df[so_digitos(df["cnpj_fundo_classe"]).isin(cnpjs)].reset_index(drop=True)
    if df.empty:
        raise FormatoInesperado(f"informe {mes}: nenhum fundo do universo")
    return df


# ---------------------------------------------------------------- cadastro

def _vazio(s: pd.Series) -> pd.Series:
    return s.isna() | (s.astype(str).str.strip() == "")


def _ou_none(s: pd.Series) -> pd.Series:
    return s.astype(object).where(~_vazio(s), None)


def _data(s: pd.Series) -> pd.Series:
    """aaaa-mm-dd -> date; vazio -> None; outro formato: FormatoInesperado."""
    vazio = _vazio(s)
    try:
        d = pd.to_datetime(s.where(~vazio), format="%Y-%m-%d")
    except ValueError as e:
        raise FormatoInesperado(f"data fora do formato aaaa-mm-dd: {e}") from e
    return d.dt.date.astype(object).where(~vazio, None)


def _num(s: pd.Series) -> pd.Series:
    """Número com ponto decimal; vazio -> NaN; texto: FormatoInesperado."""
    try:
        return pd.to_numeric(s.where(~_vazio(s))).astype("float64")
    except ValueError as e:
        raise FormatoInesperado(f"número fora do formato: {e}") from e


def _menor_data(a: pd.Series, b: pd.Series) -> list[date | None]:
    return [min((d for d in par if isinstance(d, date)), default=None) for par in zip(a, b)]


def _exigir_valores_conhecidos(df: pd.DataFrame, nome: str) -> None:
    """Valor novo numa coluna que decide quem entra na base ou qual regra dispara: FormatoInesperado.
    Sem isto, um "Sim" no lugar de "S" viraria dado ausente ou fundo exclusivo na base, sem aviso."""
    for coluna, conhecidos in VALORES_CONHECIDOS.items():
        if coluna in df:
            novos = set(df[coluna].map(normalizar)) - conhecidos - {""}
            if novos:
                raise FormatoInesperado(f"{nome}: valores novos em {coluna}: {sorted(novos)[:10]}")


def universo(registro_classe: pd.DataFrame, registro_subclasse: pd.DataFrame) -> pd.DataFrame:
    """Classes (e subclasses) que entram na base, uma linha por série de cota (decisoes.md D21).

    FIF em funcionamento normal, das CLASSES, não exclusivo, para público geral ou qualificado. Em classe com
    subclasses ativas, público e exclusividade valem por subclasse, e cada subclasse é uma linha."""
    c = registro_classe.copy()
    c["cnpj"] = so_digitos(c["cnpj_classe"])
    c["classe_fundo"] = c["classificacao"].map(lambda v: CLASSES.get(normalizar(v)))
    c = c[(c["tipo_classe"].map(normalizar) == TIPO_CLASSE_FIF) & (c["situacao"].map(normalizar) == SITUACAO_ATIVA)
          & c["classe_fundo"].notna()]
    _exigir_valores_conhecidos(c, "registro_classe")
    # A CVM repete alguns CNPJs com registros diferentes: fica o mais recente.
    c = c.sort_values(["data_registro", "id_registro_classe"]).drop_duplicates("cnpj", keep="last")

    s = registro_subclasse[registro_subclasse["situacao"].map(normalizar) == SITUACAO_ATIVA]
    _exigir_valores_conhecidos(s, "registro_subclasse")
    s = s.drop_duplicates(["id_registro_classe", "id_subclasse"], keep="last")
    com_sub = c["id_registro_classe"].isin(s["id_registro_classe"])

    sem = c[~com_sub].copy()
    sem["id_subclasse"], sem["nome"] = "", sem["denominacao_social"]
    sub = c[com_sub].drop(columns=["publico_alvo", "exclusivo", "forma_condominio"]).merge(
        s.rename(columns={"denominacao_social": "nome_subclasse"}).drop(columns="situacao"), on="id_registro_classe")
    sub["nome"] = sub["denominacao_social"] + " - " + sub["nome_subclasse"]
    u = pd.concat([sem, sub.drop(columns="nome_subclasse")], ignore_index=True)

    u["publico_alvo"] = u["publico_alvo"].map(lambda v: PUBLICOS.get(normalizar(v)))
    u = u[u["publico_alvo"].notna() & (u["exclusivo"].str.strip().str.upper() != "S")].copy()
    if u.empty:
        raise FormatoInesperado("nenhum fundo no universo: os valores do registro da CVM mudaram")
    u["fundo_id"] = u["cnpj"].where(u["id_subclasse"] == "", u["cnpj"] + "-" + u["id_subclasse"])
    return u.sort_values("fundo_id").reset_index(drop=True)


def liquidez(extrato: pd.DataFrame) -> pd.DataFrame:
    """Prazo de resgate por CNPJ: dias do pedido ao pagamento + carência (decisoes.md D24).

    QT_DIA_PAGTO_RESGATE conta a partir do pedido. Quando vem menor que o prazo de conversão, foi preenchido
    como prazo depois da conversão: soma os dois. Sem conversão ou sem pagamento: None."""
    e = extrato.sort_values("dt_comptc").copy()
    e["cnpj"] = so_digitos(e["cnpj_fundo_classe"])
    e = e.drop_duplicates("cnpj", keep="last").reset_index(drop=True)
    conv, pag = _num(e["qt_dia_conversao_cota"]), _num(e["qt_dia_pagto_resgate"])
    total = pag.where(pag >= conv, conv + pag) + _num(e["qt_dia_resgate_cotas"]).fillna(0)
    ok = (conv >= 0) & (pag >= 0) & (total >= 0)  # NaN dá False
    tipo = e["tp_dia_pagto_resgate"].map(normalizar)
    tipo = ["uteis" if "UTEIS" in t else "corridos" if "CORRIDOS" in t else None for t in tipo]
    return pd.DataFrame({
        "cnpj": e["cnpj"], "data_extrato": _data(e["dt_comptc"]),
        "liquidez_dias": pd.Series([int(t) if k else None for t, k in zip(total, ok)], dtype=object),
        "liquidez_tipo_dia": pd.Series([t if k else None for t, k in zip(tipo, ok)], dtype=object),
    })


def classificar_di(nomes: pd.Series, padrao: str, exclusao: str) -> pd.Series:
    """True onde a denominação normalizada casa com `padrao` e não com `exclusao` (gold.parametros, D23)."""
    try:
        sim, nao = re.compile(padrao), re.compile(exclusao)
    except re.error as e:
        raise FormatoInesperado(f"expressão regular inválida em padrao_nome_fundo_di*: {e}") from e
    return nomes.map(normalizar).map(lambda n: bool(sim.search(n)) and not nao.search(n)).astype(bool)


def silver_fundos(registro: dict[str, pd.DataFrame], extrato: pd.DataFrame, parametros: dict,
                  expansoes: dict[str, str]) -> pd.DataFrame:
    """Universo tipado: características, gestor, administrador e prazo de resgate. Uma linha por fundo_id."""
    u = universo(registro["registro_classe"], registro["registro_subclasse"])
    f = registro["registro_fundo"].drop_duplicates("id_registro_fundo", keep="last")
    f = f[["id_registro_fundo", "data_constituicao", "cnpj_administrador", "administrador", "tipo_pessoa_gestor",
           "cpf_cnpj_gestor", "gestor"]].rename(columns={"data_constituicao": "data_constituicao_fundo"})
    u = u.merge(f, on="id_registro_fundo", how="left", validate="many_to_one")
    u = u.merge(liquidez(extrato), on="cnpj", how="left", validate="many_to_one")

    di = (u["classe_fundo"] == "renda_fixa") & classificar_di(
        u["denominacao_social"], parametros["padrao_nome_fundo_di"], parametros["padrao_nome_fundo_di_exclusao"])
    condominio = u["forma_condominio"].map(normalizar).map({"ABERTO": "aberto", "FECHADO": "fechado"})
    # O extrato é da classe: não vale para subclasse (pode ter prazo próprio) nem para fundo fechado (sem resgate).
    usa_extrato = (u["id_subclasse"] == "") & (condominio != "fechado")
    # CPF de gestor pessoa física não vai para a silver.
    gestor_pj = u["tipo_pessoa_gestor"].astype(str).str.strip().str.upper() == "PJ"

    return pd.DataFrame({
        "fundo_id": u["fundo_id"], "cnpj": u["cnpj"], "id_subclasse": _ou_none(u["id_subclasse"]),
        "nome": u["nome"].str.split().str.join(" "),  # tira espaços repetidos e não separáveis
        "nome_busca": u["nome"].map(lambda n: " ".join(termos(n, expansoes))),
        "classe_cvm": u["classificacao"].str.strip(), "classe_anbima": _ou_none(u["classificacao_anbima"]),
        "classe_fundo": u["classe_fundo"].where(~di, "di"),
        "classe_fundo_origem": np.where(di, "denominacao", "cadastro_cvm"),
        "eh_fic": u["classe_cotas"].str.strip().str.upper().map(lambda v: {"S": True, "N": False}.get(v)).astype(object),
        "publico_alvo": u["publico_alvo"], "condominio": _ou_none(condominio),
        "indicador_desempenho": _ou_none(u["indicador_desempenho"]),
        "data_constituicao": _menor_data(_data(u["data_constituicao"]), _data(u["data_constituicao_fundo"])),
        "liquidez_dias": _ou_none(u["liquidez_dias"]).where(usa_extrato, None),
        "liquidez_tipo_dia": _ou_none(u["liquidez_tipo_dia"]).where(usa_extrato, None),
        "data_extrato": _ou_none(u["data_extrato"]).where(usa_extrato, None),
        "cnpj_administrador": _ou_none(so_digitos(u["cnpj_administrador"])),
        "administrador": _ou_none(u["administrador"]),
        "cnpj_gestor": _ou_none(so_digitos(u["cpf_cnpj_gestor"]).where(gestor_pj, "")),
        "gestor": _ou_none(u["gestor"]),
    })


# ---------------------------------------------------------------- informe diário

def silver_informe(bronze_mes: pd.DataFrame) -> pd.DataFrame:
    """Um mês da bronze -> tipado, sem linhas repetidas. Cota zerada fica aqui (AVISO) e sai na gold.

    Na migração para a RCVM 175, o mesmo fundo aparece no mesmo dia como fundo e como classe: fica a classe.
    Repetição dentro do mesmo tipo não é resolvida aqui; a checagem de chave dá FALHA."""
    sub = bronze_mes["id_subclasse"].fillna("").astype(str).str.strip()
    cnpj = so_digitos(bronze_mes["cnpj_fundo_classe"])
    df = pd.DataFrame({
        "fundo_id": cnpj.where(sub == "", cnpj + "-" + sub), "data": _data(bronze_mes["dt_comptc"]),
        "cota": _num(bronze_mes["vl_quota"]), "patrimonio": _num(bronze_mes["vl_patrim_liq"]),
        "cotistas": _num(bronze_mes["nr_cotst"]),
    })
    df["classe"] = bronze_mes["tp_fundo_classe"].map(normalizar).str.startswith(PREFIXO_TIPO_PREFERIDO)
    df = df.drop_duplicates()
    migrou = df.groupby(["fundo_id", "data"])["classe"].transform("any")
    df = df[df["classe"] | ~migrou].drop(columns="classe")
    return df.sort_values(["fundo_id", "data"]).reset_index(drop=True)


# ---------------------------------------------------------------- gold

def _dias(datas) -> np.ndarray:
    """Datas -> dias desde 1970 (int64)."""
    return np.array(list(datas), dtype="datetime64[D]").astype("int64")


def _datas(dias: np.ndarray) -> np.ndarray:
    return dias.astype("datetime64[D]").astype(object)


# Chave única de (fundo, dia) num só inteiro: posição do fundo * _BASE_DIA + dia.
_BASE_DIA = 1_000_000


def rentabilidade_fundos(fundo_ids: list[str], cotas: pd.DataFrame, cdi: pd.DataFrame,
                         data_max: date) -> pd.DataFrame:
    """12/24/36 meses por fundo, com o CDI exatamente entre as mesmas datas (decisoes.md D26).

    cotas: [fundo_id, data, cota] com cota > 0; cdi: [data, indice_acumulado]; data_max: última data do informe.
    Rentabilidade nula sempre vem com motivo_nulo. Mesma definição de transforma.rentabilidade, mas todos os
    fundos de uma vez em vetores: no Job, um laço por fundo custava de 40 a 150 ms cada (são mais de 9 mil)."""
    n = len(fundo_ids)
    pos = pd.Index(fundo_ids).get_indexer(cotas["fundo_id"])
    usa = pos >= 0
    chave = pos[usa].astype("int64") * _BASE_DIA + _dias(cotas["data"])[usa]
    ordem = np.argsort(chave, kind="stable")
    chave, v = chave[ordem], cotas["cota"].to_numpy(dtype="float64")[usa][ordem]
    dono, dia = chave // _BASE_DIA, chave % _BASE_DIA
    # Saltos acumulados: quantos há entre duas posições da mesma série = diferença dos acumulados.
    salto = np.zeros(len(v), dtype="int64")
    salto[1:] = (np.abs(v[1:] / v[:-1] - 1) > dq.MAX_SALTO_COTA) & (dono[1:] == dono[:-1])
    saltos = np.cumsum(salto)

    ordem_cdi = np.argsort(_dias(cdi["data"]), kind="stable")
    d_cdi = _dias(cdi["data"])[ordem_cdi]
    v_cdi = cdi["indice_acumulado"].to_numpy(dtype="float64")[ordem_cdi]
    maximo = int(_dias([data_max])[0])
    tol = TOLERANCIA_INICIO_DIAS["diaria"]
    fundos = np.arange(n, dtype="int64")

    def ate(dias) -> tuple[np.ndarray, np.ndarray]:
        """Posição do último ponto de cada fundo com dia <= dias, e se ele existe (senão, posição 0)."""
        k = np.searchsorted(chave, fundos * _BASE_DIA + dias, side="right") - 1
        existe = k >= 0
        existe[existe] = dono[k[existe]] == fundos[existe]
        return np.where(existe, k, 0), existe

    def cdi_em(dias: np.ndarray) -> np.ndarray:
        k = np.searchsorted(d_cdi, dias, side="right") - 1
        return np.where(k >= 0, v_cdi[np.maximum(k, 0)], np.nan)

    if not len(chave):  # nenhum fundo com cota: um ponto que não é de ninguém evita índice vazio
        chave, dono, dia, v, saltos = (np.array([x]) for x in (-1, -1, 0, 1.0, 0))
    # Fundo e CDI terminam no mesmo dia: um dia a mais de CDI já muda o veredito perto do piso.
    f, tem_cota = ate(d_cdi[-1])
    ultima, _ = ate(_BASE_DIA - 1)
    fim = np.where(tem_cota, dia[f], min(int(d_cdi[-1]), maximo))
    parado = maximo - dia[ultima] > dq.MAX_DIAS_ATRASO_DIARIO

    partes = []
    for meses in JANELAS_MESES:
        unicos, inverso = np.unique(fim, return_inverse=True)
        alvo = _dias([_inicio_alvo(d, meses) for d in _datas(unicos)])[inverso]
        i, cobre = ate(alvo)
        motivo = np.select(
            [~tem_cota, parado, ~cobre, alvo - dia[i] > tol, saltos[f] - saltos[i] > 0],
            ["sem_cotas", "cota_desatualizada", "historico_insuficiente", "buraco_no_inicio_da_janela", "salto_de_cota"],
            default="").astype(object)
        ok = motivo == ""
        inicio = np.where(ok, dia[i], alvo)
        rent = np.where(ok, v[f] / v[i] - 1, np.nan)
        bm = cdi_em(fim) / cdi_em(inicio) - 1
        partes.append(pd.DataFrame({
            "fundo_id": fundo_ids, "janela_meses": meses, "data_ref": _datas(fim), "data_inicio": _datas(inicio),
            "rentabilidade": rent, "benchmark": "cdi", "rentabilidade_benchmark": bm,
            "pct_benchmark": rent / np.where(bm == 0, np.nan, bm), "motivo_nulo": np.where(ok, None, motivo)}))
    return pd.concat(partes, ignore_index=True).sort_values(["fundo_id", "janela_meses"], ignore_index=True)


COLUNAS_GOLD_FUNDOS = [
    "fundo_id", "cnpj", "id_subclasse", "nome", "nome_busca", "classe", "classe_fundo", "classe_fundo_origem",
    "classe_cvm", "classe_anbima", "eh_fic", "publico_alvo", "condominio", "liquidez_dias", "liquidez_tipo_dia",
    "data_extrato", "data_constituicao", "historico_anos", "rentab_vs_cdi_12m", "emissor_segmento",
    "cnpj_administrador", "administrador", "cnpj_gestor", "gestor", "gestor_segmento",
    "indicador_desempenho", "data_ref", "cota",
    "patrimonio", "cotistas"]


def gold_fundos(silver: pd.DataFrame, resumo: pd.DataFrame, rentab: pd.DataFrame, data_max: date,
                emissores: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por fundo com as características do motor. resumo: [fundo_id, primeira_data, data_ref, cota,
    patrimonio, cotistas], da última cota válida. emissores: silver.emissores. emissor_segmento é o do
    administrador e gestor_segmento, o do gestor (decisoes.md D27)."""
    g = silver.merge(resumo, on="fundo_id", how="left", validate="one_to_one")
    doze = rentab[rentab["janela_meses"] == 12].set_index("fundo_id")["pct_benchmark"]
    g["historico_anos"] = [None if d is None else float(np.floor((data_max - d).days / 365.25 * 10) / 10)
                           for d in _menor_data(g["data_constituicao"], g["primeira_data"])]
    g["rentab_vs_cdi_12m"] = g["fundo_id"].map(doze)
    g["classe"] = "fundo"
    g["emissor_segmento"] = segmento_por_cnpj(g["cnpj_administrador"], emissores)
    g["gestor_segmento"] = segmento_por_cnpj(g["cnpj_gestor"], emissores)
    return g[COLUNAS_GOLD_FUNDOS]


def ler_ref_termos(caminho_ou_buffer) -> pd.DataFrame:
    """etl/seeds/ref_termos_busca.csv (linhas com # são o cabeçalho de fonte)."""
    ref = pd.read_csv(caminho_ou_buffer, comment="#", dtype=str, keep_default_na=False)
    if list(ref.columns) != ["termo", "expansao"]:
        raise FormatoInesperado(f"colunas de ref_termos_busca: {list(ref.columns)}")
    if ref["termo"].duplicated().any() or (ref["termo"] == "").any() or (ref["termo"] != ref["termo"].map(normalizar)).any():
        raise FormatoInesperado("ref_termos_busca: termo repetido, vazio ou não normalizado")
    return ref
