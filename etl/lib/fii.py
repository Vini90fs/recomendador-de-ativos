"""Transformações puras (pandas) dos FIIs: cadastro da B3 + informes mensal e trimestral da CVM.

Universo: todos os FIIs listados na B3, nunca uma lista escolhida. tipo_fii vem da composição do ativo e nunca
do nome do fundo; sem evidência fica nulo. A silver tem só fatos; os cortes (gold.parametros) entram na gold.
Decisões em docs/decisoes.md, D35 e D37 a D39."""
from __future__ import annotations

import io
import re
import zipfile
from datetime import date

import numpy as np
import pandas as pd

from etl.lib.fundos import so_digitos
from etl.lib.transforma import FormatoInesperado
from src.texto import normalizar

URL_INFORME = "https://dados.cvm.gov.br/dados/FII/DOC/INF_{doc}/DADOS/inf_{doc_min}_fii_{ano}.zip"
# O informe do trimestre sai cerca de 45 dias depois; o do mês, até 15. Mais velho que isto é fundo que parou de informar.
MAX_DIAS_INFORME = 270

ID = ["CNPJ_Fundo_Classe", "Data_Referencia", "Versao"]
# Grupos do ativo (informe mensal). Terreno e imóvel em obra são desenvolvimento. Imóvel pronto à venda fica fora:
# pode ser estoque de incorporação ou fundo de renda se desfazendo da carteira, e o informe não diz qual.
GRUPOS = {
    "pct_tijolo": ["Imoveis_Renda_Acabados"],
    "pct_desenvolvimento": ["Terrenos", "Imoveis_Renda_Construcao", "Imoveis_Venda_Construcao"],
    "pct_papel": ["CRI", "CRI_CRA", "Letras_Hipotecarias", "LCI", "LCI_LCA", "LIG", "Debentures", "Cedulas_Debentures"],
    "pct_cotas_fii": ["FII"],
}
TIPO_DO_GRUPO = {"pct_tijolo": "tijolo", "pct_desenvolvimento": "desenvolvimento", "pct_papel": "papel",
                 "pct_cotas_fii": "fundo_de_fundos"}
TABELAS = {
    "mensal_geral": ("mensal", "inf_mensal_fii_geral", [*ID, "Nome_Fundo_Classe", "Data_Funcionamento", "Publico_Alvo",
                     "Codigo_ISIN", "Segmento_Atuacao", "Tipo_Gestao", "Nome_Administrador", "CNPJ_Administrador"]),
    "mensal_complemento": ("mensal", "inf_mensal_fii_complemento", [*ID, "Total_Numero_Cotistas", "Patrimonio_Liquido",
                           "Cotas_Emitidas", "Valor_Patrimonial_Cotas", "Percentual_Dividend_Yield_Mes"]),
    "mensal_ativo": ("mensal", "inf_mensal_fii_ativo_passivo",
                     [*ID, "Total_Investido", *(c for g in GRUPOS.values() for c in g)]),
    "trimestral_geral": ("trimestral", "inf_trimestral_fii_geral", ID),
    "trimestral_imovel": ("trimestral", "inf_trimestral_fii_imovel",
                          [*ID, "Classe", "Nome_Imovel", "Endereco", "Area", "Outras_Caracteristicas_Relevantes",
                           "Percentual_Vacancia"]),
    "trimestral_inquilino": ("trimestral", "inf_trimestral_fii_imovel_renda_acabado_inquilino",
                             [*ID, "Nome_Imovel", "Setor_Atuacao", "Percentual_Receita_Imovel", "Percentual_Receitas_FII"]),
    "trimestral_ativo": ("trimestral", "inf_trimestral_fii_ativo", [*ID, "Tipo", "Emissor", "CNPJ_Emissor"]),
}
# Categoria do cadastro da B3 que já diz o tipo (D35).
TIPO_DA_CATEGORIA = {"FIAGRO": "agro", "FIAGRO-FII": "agro", "FI-INFRA": "infraestrutura"}
CLASSE_RENDA = "IMOVEIS PARA RENDA ACABADOS"
INQUILINO_VAGO = re.compile(r"^(VAG[OA]S?|VACANTE|VACANCIA|DESOCUPAD[OA]|DISPONIVEL)\b")
# Linhas do modelo em branco da CVM que o administrador não apagou ("Setor1", "SetorN"), ou setor sem nenhuma letra.
INQUILINO_MODELO = re.compile(r"^(SETOR ?[0-9N]|[^A-Z]*)$")

UFS = "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split()
NOMES_UF = {"ACRE": "AC", "ALAGOAS": "AL", "AMAPA": "AP", "AMAZONAS": "AM", "BAHIA": "BA", "CEARA": "CE",
            "DISTRITO FEDERAL": "DF", "ESPIRITO SANTO": "ES", "GOIAS": "GO", "MARANHAO": "MA", "MATO GROSSO": "MT",
            "MATO GROSSO DO SUL": "MS", "MINAS GERAIS": "MG", "PARA": "PA", "PARAIBA": "PB", "PARANA": "PR",
            "PERNAMBUCO": "PE", "PIAUI": "PI", "RIO DE JANEIRO": "RJ", "RIO GRANDE DO NORTE": "RN",
            "RIO GRANDE DO SUL": "RS", "RONDONIA": "RO", "RORAIMA": "RR", "SANTA CATARINA": "SC", "SAO PAULO": "SP",
            "SERGIPE": "SE", "TOCANTINS": "TO"}
_SEPARADOR = re.compile(r"[,;/()|.]|\s-|-\s|-(?=[A-Z]{2}\b)|\bCEP\b|\n")
_ESTADO_DE = re.compile(r"\bESTADO D[EOA] (" + "|".join(sorted(NOMES_UF, key=len, reverse=True)) + r")\b")


def anos_informe(hoje: date) -> list[int]:
    """Ano corrente e o anterior: em janeiro o ano corrente ainda não tem informe."""
    return [hoje.year - 1, hoje.year]


def ler_informe(conteudo: bytes, documento: str, ano: int) -> dict[str, pd.DataFrame]:
    """ZIP anual da CVM -> {tabela: DataFrame de texto com as colunas usadas}."""
    saida = {}
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        for tabela, (doc, arquivo, colunas) in TABELAS.items():
            if doc != documento:
                continue
            nome = f"{arquivo}_{ano}.csv"
            if nome not in z.namelist():
                raise FormatoInesperado(f"informe {documento} de FII {ano} sem {nome}")
            # QUOTE_NONE: os textos livres têm aspas soltas que não são delimitador.
            df = pd.read_csv(z.open(nome), sep=";", encoding="latin-1", dtype=str, quoting=3)
            faltam = sorted(set(colunas) - set(df.columns))
            if faltam:
                raise FormatoInesperado(f"{nome} sem as colunas {faltam}")
            saida[tabela] = df[colunas]
    return saida


def baixar_informes(baixar, hoje: date) -> dict[str, pd.DataFrame]:
    """Os informes mensal e trimestral dos dois anos, juntos por tabela, com a URL de cada linha."""
    partes = {t: [] for t in TABELAS}
    for documento in ("mensal", "trimestral"):
        for ano in anos_informe(hoje):
            url = URL_INFORME.format(doc=documento.upper(), doc_min=documento, ano=ano)
            for tabela, df in ler_informe(baixar(url), documento, ano).items():
                partes[tabela].append(df.assign(fonte_url=url))
    return {t: pd.concat(p, ignore_index=True) for t, p in partes.items()}


def para_bronze(df: pd.DataFrame) -> pd.DataFrame:
    df = df.rename(columns=str.lower).astype(object)
    return df.where(df.notna(), None)


def de_bronze(tabela: str, df: pd.DataFrame) -> pd.DataFrame:
    """Linhas de bronze.cvm_fii_* com os nomes de coluna da CVM."""
    colunas = TABELAS[tabela][2]
    return df[[c.lower() for c in colunas]].set_axis(colunas, axis=1)


def _num(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def ultimo_informe(df: pd.DataFrame) -> pd.DataFrame:
    """Linhas do último período de cada fundo, na última versão entregue."""
    d = df.assign(cnpj=so_digitos(df["CNPJ_Fundo_Classe"]), versao=_num(df["Versao"]).fillna(0))
    chave = d["Data_Referencia"] + d["versao"].astype(int).astype(str).str.zfill(5)
    return d[chave == chave.groupby(d["cnpj"]).transform("max")].reset_index(drop=True)


def uf_do_endereco(*textos) -> str | None:
    """UF escrita no endereço ou no nome do imóvel, pelo último trecho que é uma sigla ou o nome de um estado.

    Só aceita a sigla sozinha entre separadores ou no fim de um trecho ("Cidade SP"), para não ler abreviação
    de rua como estado ("Al. Santos"). Ilegível: None, nunca um palpite."""
    for texto in textos:
        if not isinstance(texto, str):
            continue
        if achado := _ESTADO_DE.search(normalizar(texto)):
            return NOMES_UF[achado.group(1)]
        trechos = [t.strip() for t in _SEPARADOR.split(texto) if t and t.strip()]
        for i, t in reversed(list(enumerate(trechos))):
            palavras = t.split()
            if palavras[-1] in UFS and (len(palavras) > 1 or i > 0):
                return palavras[-1]
            if normalizar(t) in NOMES_UF and i > 0:
                return NOMES_UF[normalizar(t)]
    return None


def _ou_none(s: pd.Series) -> pd.Series:
    s = s.astype(object)
    return s.where(s.notna(), None)


def _inteiros(s: pd.Series) -> pd.Series:
    """Contagem com ausentes: int ou None (a coluna do pandas viraria float)."""
    return pd.Series([None if pd.isna(v) else int(v) for v in s], index=s.index, dtype=object)


def composicao(ativo: pd.DataFrame) -> pd.DataFrame:
    """Fração do total investido em cada grupo, por CNPJ. Total ausente ou zero: tudo nulo."""
    total = _num(ativo["Total_Investido"])
    total = total.where(total > 0)
    saida = pd.DataFrame({"cnpj": ativo["cnpj"]})
    for grupo, colunas in GRUPOS.items():
        saida[grupo] = (sum(_num(ativo[c]).fillna(0) for c in colunas) / total).astype(float)
    return saida


def fiis_na_carteira(ativo: pd.DataFrame) -> pd.Series:
    """CNPJ -> quantos FIIs diferentes o fundo tem na carteira."""
    f = ativo[ativo["Tipo"].map(normalizar) == "FII"]
    emissor = f["CNPJ_Emissor"].fillna(f["Emissor"])
    return emissor.groupby(f["cnpj"]).nunique()


# ---------------------------------------------------------------- silver: fatos, sem cortes

SILVER_FII = ["ticker", "cnpj", "nome", "nome_cvm", "categoria_b3", "classificacao_b3", *GRUPOS, "fiis_na_carteira",
              "segmento_cvm", "publico_alvo", "administrador", "cotistas", "patrimonio", "valor_patrimonial_cota",
              "data_funcionamento", "data_informe_mensal", "data_informe_trimestral"]
SILVER_IMOVEIS = ["cnpj", "nome_imovel", "endereco", "uf", "area", "vacancia"]
SILVER_INQUILINOS = ["cnpj", "nome_imovel", "setor", "receita_imovel"]


def listados_com_ticker(listados: pd.DataFrame) -> pd.DataFrame:
    """Fundos da B3 que já têm ticker. Ticker ou CNPJ repetido levanta: a ligação com a CVM ficaria ambígua."""
    b = pd.DataFrame({"ticker": listados["ticker"].fillna("").str.strip().str.upper(),
                      "cnpj": so_digitos(listados["cnpj"].fillna("")).str.zfill(14),
                      "nome": listados["nome"].str.split().str.join(" "), "categoria_b3": listados["categoria"],
                      "classificacao_b3": listados["classificacao"]})
    b = b[b["ticker"] != ""].reset_index(drop=True)
    for col in ("ticker", "cnpj"):
        repetidos = sorted(b.loc[b[col].duplicated(), col].unique())
        if repetidos:
            raise FormatoInesperado(f"cadastro da B3 com {col} repetido: {repetidos[:5]}")
    return b


def silver_fii(listados: pd.DataFrame, informes: dict[str, pd.DataFrame], hoje: date) -> dict[str, pd.DataFrame]:
    """{fii, imoveis, inquilinos}. `fii` tem uma linha por fundo listado com ticker, mesmo sem informe na CVM."""
    b = listados_com_ticker(listados)
    ult = {t: ultimo_informe(df) for t, df in informes.items()}
    ult = {t: d[d["cnpj"].isin(b["cnpj"])] for t, d in ult.items()}

    def recente(tabela: str) -> pd.DataFrame:
        d = ult[tabela]
        dias = (pd.Timestamp(hoje) - pd.to_datetime(d["Data_Referencia"])).dt.days
        return d[dias <= MAX_DIAS_INFORME].drop_duplicates("cnpj", keep="last")

    geral, comp, ativo = recente("mensal_geral"), recente("mensal_complemento"), recente("mensal_ativo")
    # As linhas de imóvel valem só se forem do último trimestre informado: fundo que vendeu tudo não tem linha nova.
    atual = recente("trimestral_geral").set_index("cnpj")["Data_Referencia"]
    tri = {t: ult[t][ult[t]["Data_Referencia"] == ult[t]["cnpj"].map(atual)]
           for t in ("trimestral_imovel", "trimestral_inquilino", "trimestral_ativo")}

    f = b.merge(pd.DataFrame({
        "cnpj": geral["cnpj"], "segmento_cvm": geral["Segmento_Atuacao"], "publico_alvo": geral["Publico_Alvo"],
        "administrador": geral["Nome_Administrador"], "nome_cvm": geral["Nome_Fundo_Classe"],
        "data_funcionamento": pd.to_datetime(geral["Data_Funcionamento"], errors="coerce").dt.date,
        "data_informe_mensal": pd.to_datetime(geral["Data_Referencia"]).dt.date}),
        on="cnpj", how="left", validate="one_to_one")
    f = f.merge(pd.DataFrame({
        "cnpj": comp["cnpj"], "cotistas": _num(comp["Total_Numero_Cotistas"]).astype(float),
        "patrimonio": _num(comp["Patrimonio_Liquido"]).astype(float),
        "valor_patrimonial_cota": _num(comp["Valor_Patrimonial_Cotas"]).astype(float)}),
        on="cnpj", how="left", validate="one_to_one")
    f = f.merge(composicao(ativo), on="cnpj", how="left", validate="one_to_one")
    f["data_informe_trimestral"] = pd.to_datetime(f["cnpj"].map(atual)).dt.date
    f["fiis_na_carteira"] = _inteiros(f["cnpj"].map(fiis_na_carteira(tri["trimestral_ativo"])))

    im = tri["trimestral_imovel"]
    im = im[im["Classe"].map(normalizar) == CLASSE_RENDA]
    vacancia, area = _num(im["Percentual_Vacancia"]).astype(float), _num(im["Area"]).astype(float)
    imoveis = pd.DataFrame({
        "cnpj": im["cnpj"], "nome_imovel": im["Nome_Imovel"], "endereco": im["Endereco"],
        "uf": [uf_do_endereco(e, n) for e, n in zip(im["Endereco"], im["Nome_Imovel"])],
        "area": area.where(area > 0), "vacancia": vacancia.where(vacancia.between(0, 1))})
    chave = pd.DataFrame({"c": imoveis["cnpj"], "n": imoveis["nome_imovel"].map(normalizar),
                          "e": imoveis["endereco"].map(normalizar)})
    imoveis = imoveis[~chave.duplicated()]

    iq = tri["trimestral_inquilino"]
    setor = iq["Setor_Atuacao"].map(normalizar)
    receita = _num(iq["Percentual_Receita_Imovel"]).astype(float)
    sem_receita = (receita.fillna(0) == 0) & (_num(iq["Percentual_Receitas_FII"]).fillna(0) == 0)
    vago = setor.map(lambda t: bool(INQUILINO_VAGO.match(t))).astype(bool)
    modelo = setor.map(lambda t: bool(INQUILINO_MODELO.match(t))).astype(bool) & sem_receita
    inquilinos = pd.DataFrame({"cnpj": iq["cnpj"], "nome_imovel": iq["Nome_Imovel"], "setor": iq["Setor_Atuacao"],
                               "receita_imovel": receita})[~(vago | modelo)]
    saida = {"fii": f[SILVER_FII].sort_values("ticker"), "imoveis": imoveis[SILVER_IMOVEIS],
             "inquilinos": inquilinos[SILVER_INQUILINOS]}
    return {k: d.apply(_ou_none).reset_index(drop=True) for k, d in saida.items()}


# ---------------------------------------------------------------- gold: cortes de gold.parametros

def tipo_pela_composicao(c: pd.DataFrame, corte: float) -> tuple[pd.Series, pd.Series]:
    """(tipo_fii, tipo_motivo). Um grupo com a fração mínima define o tipo. Vários grupos que só juntos chegam a
    ela: híbrido. O resto (imóvel dentro de empresas, caixa, outros ativos) não diz o tipo: nulo."""
    g = c[list(GRUPOS)].apply(pd.to_numeric)
    maior = g.fillna(-1).to_numpy().argmax(axis=1)
    valor = g.fillna(-1).to_numpy().max(axis=1)
    nomes = np.array([TIPO_DO_GRUPO[k] for k in GRUPOS], dtype=object)
    sem = g.isna().all(axis=1).to_numpy()
    hibrido = g.sum(axis=1).to_numpy() >= corte
    tipo = np.where(valor >= corte, nomes[maior], np.where(hibrido & ~sem, "hibrido", None))
    motivo = np.where(valor >= corte, "composicao_do_ativo", np.where(
        sem, "sem_dados_cvm", np.where(hibrido, "nenhum_grupo_predomina", "ativo_fora_dos_grupos")))
    return pd.Series(tipo, index=c.index, dtype=object), pd.Series(motivo, index=c.index, dtype=object)


def linhas_de_inquilino(inquilinos: pd.DataFrame, min_receita_unico: float) -> pd.Series:
    """CNPJ -> linhas de inquilino. É aproximação: o informe traz uma linha por locatário de cada imóvel, sem o
    nome dele, e o mesmo locatário em dois imóveis conta duas vezes.

    Uma linha só vale como inquilino único se ela responde pela receita do imóvel; senão é informe resumido ou
    incompleto, e a contagem fica de fora."""
    g = _num(inquilinos["receita_imovel"]).fillna(0).groupby(inquilinos["cnpj"])
    n = g.size()
    return n[(n > 1) | (g.max() >= min_receita_unico)]


def resumo_dos_imoveis(imoveis: pd.DataFrame, parametros: dict) -> pd.DataFrame:
    """Por CNPJ: imóveis de renda prontos, UFs lidas, imóveis sem UF, fração rural e vacância pela área.

    Parte dos fundos preenche a vacância ao contrário (1 = ocupado) e o informe não permite saber quais: acima do
    limite confiável ela fica nula."""
    nome, endereco = imoveis["nome_imovel"].map(normalizar), imoveis["endereco"].map(normalizar)
    # "Fazenda" no endereço costuma ser nome de bairro; no nome do imóvel, não.
    no_nome, no_endereco = re.compile(parametros["padrao_imovel_rural"]), re.compile(parametros["padrao_endereco_rural"])
    rural = [bool(no_nome.search(n) or no_endereco.search(e)) for n, e in zip(nome, endereco)]
    vac, area = _num(imoveis["vacancia"]).astype(float), _num(imoveis["area"]).astype(float)
    ok = vac.notna() & area.notna()
    r = pd.DataFrame({"cnpj": imoveis["cnpj"], "uf": imoveis["uf"], "sem_uf": imoveis["uf"].isna(),
                      "rural": pd.Series(rural, index=imoveis.index, dtype=float),
                      "area_ok": area.where(ok, 0), "area_vaga": (vac * area).where(ok, 0)})
    g = r.groupby("cnpj")
    vacancia = g["area_vaga"].sum() / g["area_ok"].sum().replace(0, np.nan)
    return pd.DataFrame({
        "n_imoveis": g.size(), "ufs_lidas": g["uf"].nunique(), "imoveis_sem_uf": g["sem_uf"].sum(),
        "pct_imoveis_rurais": g["rural"].mean(),
        "vacancia": vacancia.mask(vacancia > parametros["fii_max_vacancia_confiavel"])}).reset_index()


CONTAGENS = ["fiis_na_carteira", "n_imoveis", "n_inquilinos", "n_regioes", "ufs_lidas", "imoveis_sem_uf"]
GOLD_FII = ["ticker", "cnpj", "nome", "nome_busca", "classe", "tipo_fii", "tipo_motivo", "categoria_b3",
            "classificacao_b3", *GRUPOS, *CONTAGENS, "pct_imoveis_rurais", "vacancia", "segmento_cvm", "publico_alvo",
            "administrador", "cotistas", "patrimonio", "valor_patrimonial_cota", "data_funcionamento",
            "data_informe_mensal", "data_informe_trimestral"]


def gold_fii(silver: dict[str, pd.DataFrame], parametros: dict) -> pd.DataFrame:
    """Uma linha por fundo listado, com as características do motor. `parametros`: gold.parametros já tipados."""
    f = silver["fii"].merge(resumo_dos_imoveis(silver["imoveis"], parametros), on="cnpj", how="left", validate="one_to_one")
    linhas = linhas_de_inquilino(silver["inquilinos"], parametros["fii_min_receita_inquilino_unico"])
    linhas = f["cnpj"].map(linhas).astype(float)
    f["classe"], f["nome_busca"] = "fii", f["nome"].map(normalizar)

    f["tipo_fii"], f["tipo_motivo"] = tipo_pela_composicao(f, parametros["fii_corte_tipo_predominante"])
    # Cota de poucos FIIs é imóvel ou papel dentro de veículo próprio, não fundo de fundos (D38).
    muitos = _num(f["fiis_na_carteira"]) >= parametros["fii_min_fundos_na_carteira"]
    poucos = (f["tipo_fii"] == "fundo_de_fundos") & ~muitos
    f.loc[poucos, "tipo_motivo"] = "cotas_de_poucos_fiis"
    f["tipo_fii"] = f["tipo_fii"].mask(poucos, None)
    # Agro (D35): maioria rural só reprova com o termo regulatório na denominação; sem ele, o tipo fica nulo.
    fiagro = re.compile(parametros["padrao_nome_fiagro"])
    nomes = (f["nome"].fillna("") + " " + f["nome_cvm"].fillna("")).map(normalizar)
    tem_termo = nomes.map(lambda n: bool(fiagro.search(n))).astype(bool)
    rural = (f["pct_imoveis_rurais"] > parametros["fii_corte_imoveis_rurais"]) & f["tipo_fii"].isin(["tijolo", "hibrido"])
    f.loc[rural & tem_termo, ["tipo_fii", "tipo_motivo"]] = ["agro", "fiagro_com_maioria_rural"]
    f.loc[rural & ~tem_termo, "tipo_motivo"] = "maioria_rural_sem_fiagro"
    f["tipo_fii"] = f["tipo_fii"].mask(rural & ~tem_termo, None)
    # A categoria oficial da B3 vale mais que a composição.
    da_b3 = f["categoria_b3"].map(TIPO_DA_CATEGORIA)
    f["tipo_fii"] = f["tipo_fii"].where(da_b3.isna(), da_b3)
    f.loc[da_b3.notna(), "tipo_motivo"] = "categoria_b3"

    # Contagem que pode estar incompleta não vira número: UF ilegível só é ignorada se as lidas já bastam.
    incompleta = (f["imoveis_sem_uf"] > 0) & (f["ufs_lidas"] < parametros["fii_min_regioes"])
    f["n_regioes"] = f["ufs_lidas"].mask(incompleta | (f["ufs_lidas"] == 0))
    # Menos linhas de inquilino que imóveis: o fundo não detalhou todos.
    parcial = f["n_imoveis"].isna() | ((linhas < f["n_imoveis"]) & (linhas < parametros["fii_min_inquilinos"]))
    f["n_inquilinos"] = linhas.mask(parcial)
    for col in CONTAGENS:
        f[col] = _inteiros(f[col])
    return f[GOLD_FII].apply(_ou_none).sort_values("ticker").reset_index(drop=True)
