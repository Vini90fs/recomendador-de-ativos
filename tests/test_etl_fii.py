"""Cadastro da B3 e transformações dos FIIs, sem rede. Nomes e CNPJs fictícios."""
import base64
import csv
import io
import json
import zipfile
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import pytest

from etl.lib import b3, dq, fii, mercado
from etl.lib.esquemas import ESQUEMAS
from etl.lib.spark_io import _python
from etl.lib.transforma import FormatoInesperado
from src.engine import avaliar, carregar

SEEDS = Path(__file__).resolve().parents[1] / "etl" / "seeds"
HOJE = date(2026, 12, 12)


@pytest.fixture(scope="module")
def motor():
    def ler(n):
        with open(SEEDS / f"{n}.csv", encoding="utf-8", newline="") as a:
            return list(csv.DictReader(a))
    return carregar(ler("regras"), ler("parametros"))


@pytest.fixture(scope="module")
def P(motor):
    return motor[1]


# ---------- B3 ----------
def _b3(fundos, total=None, detalhe=None):
    def baixar(url):
        metodo, arg = url.rsplit("/", 2)[-2:]
        q = json.loads(base64.b64decode(arg))
        if metodo == "GetListFunds":
            i = (q["pageNumber"] - 1) * 2
            return json.dumps({"page": {"totalPages": -(-len(fundos) // 2), "totalRecords": len(fundos) if total is None else total},
                               "results": fundos[i:i + 2]}).encode()
        return json.dumps(detalhe or {"acronym": q["idCEM"], "tradingCode": q["idCEM"] + "11", "cnpj": "100200300", "fundName": "F",
                                      "tradingName": "F", "classification": None}).encode()
    return baixar


def test_b3_le_todas_as_paginas_e_categorias():
    df = b3.baixar_fundos_listados(_b3([{"id": i, "acronym": s} for i, s in enumerate(["AAAA", "BBBB", "CCCC"])]))
    assert list(df.columns) == b3.COLUNAS and len(df) == 3 * len(b3.CATEGORIAS)
    assert set(df["ticker"]) == {"AAAA11", "BBBB11", "CCCC11"}


@pytest.mark.parametrize("baixar", [
    _b3([]), _b3([{"id": 1, "acronym": "AAAA"}], total=9), _b3([{"id": 1, "acronym": "AAAA"}], detalhe={"cnpj": "1"}),
    lambda u: b"<html>", lambda u: b"", lambda u: b"[]", lambda u: b'{"page": {}}'])
def test_b3_formato_inesperado_levanta(baixar):
    """O serviço não é documentado: o erro diz a fonte, a causa provável e onde corrigir."""
    with pytest.raises(FormatoInesperado, match=r"B3 .*não é uma API documentada.*etl/lib/b3\.py") as e:
        b3.baixar_fundos_listados(baixar)
    assert b3.URL_BASE in str(e.value)


@pytest.mark.parametrize("campo, valor", [("tradingCode", "-"), ("tradingCode", None), ("cnpj", "n/d"), ("fundName", "")])
def test_b3_campo_com_conteudo_ilegivel_levanta(campo, valor):
    ruim = {"acronym": "AAAA", "tradingCode": "AAAA11", "cnpj": "100200300", "fundName": "F", "tradingName": "F",
            "classification": None, campo: valor}
    with pytest.raises(FormatoInesperado, match="no formato esperado"):
        b3.baixar_fundos_listados(_b3([{"id": 1, "acronym": "AAAA"}], detalhe=ruim))


# ---------- UF ----------
@pytest.mark.parametrize("endereco, uf", [
    ("Rua X, 10, Tijuca, Rio De Janeiro/RJ, Brasil, 20511-000", "RJ"), ("Av. Y, 823 - Sorocaba SP", "SP"),
    ("Rua Z, 1, São Paulo-SP", "SP"), ("Rod. W, km 5 - Florianópolis/SC CEP:88032-001", "SC"),
    ("Na cidade de Guarulhos, Estado de São Paulo. Edifício K", "SP"), ("Campo Grande, Estado do Mato Grosso do Sul", "MS"),
    ("Av. Rio Branco, 115 - 2º andar -Rio de Janeiro", "RJ"),
    ("Al. Santos, 1800 - Jardins", None), ("Rodovia SP 101, Km 9,5", None), ("Rodovia PR-423, 3301", None),
    ("Rua São Paulo, 33", None), ("SP", None), ("", None), (None, None), (float("nan"), None)])
def test_uf_so_quando_legivel(endereco, uf):
    assert fii.uf_do_endereco(endereco) == uf


# ---------- silver ----------
def informes(ativo=None, imoveis=(), inquilinos=(), carteira=(), data="2026-10-01", tri="2026-07-01", nome="FUNDO TESTE", cnpj="00.000.000/0001-00"):
    base = {"CNPJ_Fundo_Classe": cnpj, "Versao": "1"}
    linhas = {
        "mensal_geral": [{"Data_Referencia": data, "Nome_Fundo_Classe": nome, "Data_Funcionamento": "2015-01-01"}],
        "mensal_complemento": [{"Data_Referencia": data, "Total_Numero_Cotistas": "10", "Patrimonio_Liquido": "100"}],
        "mensal_ativo": [{"Data_Referencia": data, "Total_Investido": "100", **(ativo or {})}],
        "trimestral_geral": [{"Data_Referencia": tri}],
        "trimestral_imovel": [{"Data_Referencia": tri, "Classe": "Imóveis para renda acabados", "Area": "10", "Percentual_Vacancia": "0", **i} for i in imoveis],
        "trimestral_inquilino": [{"Data_Referencia": tri, **i} for i in inquilinos],
        "trimestral_ativo": [{"Data_Referencia": tri, **i} for i in carteira]}
    return {t: pd.DataFrame([{**base, **x} for x in linhas[t]], columns=c, dtype=object) for t, (_, _, c) in fii.TABELAS.items()}


def listados(nome="FUNDO TESTE", ticker="TEST11", cnpj="100", categoria="FII"):
    return pd.DataFrame([[categoria, "1", "TEST", ticker, cnpj, nome, "T", None]], columns=b3.COLUNAS)


def dourado(P, l, inf):
    return fii.gold_fii(fii.silver_fii(l, inf, HOJE), P)


def um(P, l=None, **k):
    s = dourado(P, listados() if l is None else l, informes(**k))
    assert list(s.columns) == fii.GOLD_FII and len(s) == 1
    return s.iloc[0]


def predios(n, uf="SP", **k):
    return [{"Nome_Imovel": f"Predio {i}", "Endereco": f"Rua {i}, Cidade/{uf}", **k} for i in range(n)]


def setor(s, imovel="0", fii_="0"):
    return {"Nome_Imovel": "Predio 0", "Setor_Atuacao": s, "Percentual_Receita_Imovel": imovel, "Percentual_Receitas_FII": fii_}


CARTEIRA = [{"Tipo": "FII", "CNPJ_Emissor": str(i)} for i in range(10)]


@pytest.mark.parametrize("ativo, carteira, tipo, motivo", [
    ({"Imoveis_Renda_Acabados": "50"}, (), "tijolo", "composicao_do_ativo"),
    ({"CRI": "30", "LCI": "20"}, (), "papel", "composicao_do_ativo"),
    ({"CRI_CRA": "30", "LCI_LCA": "20"}, (), "papel", "composicao_do_ativo"),
    ({"Terrenos": "30", "Imoveis_Venda_Construcao": "30"}, (), "desenvolvimento", "composicao_do_ativo"),
    ({"Imoveis_Venda_Acabados": "100"}, (), None, "ativo_fora_dos_grupos"),
    ({"FII": "90"}, CARTEIRA, "fundo_de_fundos", "composicao_do_ativo"),
    ({"FII": "90"}, CARTEIRA[:1] * 12, None, "cotas_de_poucos_fiis"),
    ({"FII": "90"}, (), None, "cotas_de_poucos_fiis"),
    ({"Imoveis_Renda_Acabados": "49", "CRI": "49"}, (), "hibrido", "nenhum_grupo_predomina"),
    ({"CRI": "10"}, (), None, "ativo_fora_dos_grupos"),
    ({"CRI": "10", "Total_Investido": "0"}, (), None, "sem_dados_cvm"),
    ({"CRI": "10", "Total_Investido": None}, (), None, "sem_dados_cvm")])
def test_tipo_pela_composicao(P, ativo, carteira, tipo, motivo):
    r = um(P, ativo=ativo, carteira=carteira)
    assert (r["tipo_fii"], r["tipo_motivo"]) == (tipo, motivo)


def test_corte_do_tipo_vem_dos_parametros(P):
    r = um({**P, "fii_corte_tipo_predominante": 0.8}, ativo={"Imoveis_Renda_Acabados": "70", "CRI": "30"})
    assert r["tipo_fii"] == "hibrido"


@pytest.mark.parametrize("nome, tipo, motivo", [
    ("FUNDO TESTE FIAGRO", "agro", "fiagro_com_maioria_rural"), ("FUNDO TERRA AGRO", None, "maioria_rural_sem_fiagro")])
def test_agro_so_com_termo_regulatorio_e_maioria_rural(P, nome, tipo, motivo):
    rurais = [{"Nome_Imovel": f"Fazenda {i}", "Endereco": "Zona Rural, Cidade/MT"} for i in range(3)]
    r = um(P, listados(nome), ativo={"Imoveis_Renda_Acabados": "90"}, imoveis=rurais + predios(2))
    assert (r["tipo_fii"], r["tipo_motivo"]) == (tipo, motivo)


def test_fazenda_no_endereco_e_bairro_e_fiagro_sem_imovel_rural_nao_e_agro(P):
    r = um(P, listados("FUNDO FIAGRO"), ativo={"Imoveis_Renda_Acabados": "90"},
           imoveis=[{"Nome_Imovel": "Hospital", "Endereco": "Bairro Fazenda União - Cidade/ES"}])
    assert r["tipo_fii"] == "tijolo" and r["pct_imoveis_rurais"] == 0


def test_linhas_do_modelo_e_vago_nao_sao_inquilinos(P):
    modelo = [setor(s) for s in ("Setor1", "Setor2", "SetorN", "0", "Vago")]
    assert um(P, imoveis=predios(1), inquilinos=modelo)["n_inquilinos"] is None
    r = um(P, imoveis=predios(1), inquilinos=[*modelo, setor("Varejo", "0.4"), setor("Setor1", "0.6")])
    assert r["n_inquilinos"] == 2


@pytest.mark.parametrize("receita, n", [("1", 1), ("0.2", None), ("0", None)])
def test_inquilino_unico_so_se_responde_pela_receita(P, receita, n):
    assert um(P, imoveis=predios(1), inquilinos=[setor("Saude", receita)])["n_inquilinos"] == n


def test_menos_linhas_de_inquilino_que_imoveis_fica_nulo(P):
    assert um(P, imoveis=predios(6), inquilinos=[setor("Varejo", "1")] * 2)["n_inquilinos"] is None
    assert um(P, imoveis=predios(6), inquilinos=[setor("Varejo", "1")] * 5)["n_inquilinos"] == 5


def test_uf_ilegivel_fica_nula_e_nao_zero(P):
    ruim = [{"Nome_Imovel": "Galpao", "Endereco": "Rodovia, km 5"}]
    assert um(P, imoveis=ruim)["n_regioes"] is None
    assert um(P, imoveis=predios(2) + ruim)["n_regioes"] is None
    assert um(P, imoveis=predios(2))["n_regioes"] == 1
    r = um(P, imoveis=predios(1) + predios(1, "RJ") + predios(1, "MG") + ruim)
    assert (r["n_regioes"], r["imoveis_sem_uf"]) == (3, 1)


def test_vacancia_pondera_pela_area_e_acima_do_limite_fica_nula(P):
    i = predios(2)
    i[0].update(Area="30", Percentual_Vacancia="0.2")
    assert um(P, imoveis=i)["vacancia"] == pytest.approx(0.15)
    assert um(P, imoveis=predios(2, Percentual_Vacancia="1"))["vacancia"] is None


def test_usa_o_ultimo_informe_na_ultima_versao():
    d = pd.DataFrame([["1", "2026-09-01", "3", "a"], ["1", "2026-10-01", "2", "b"], ["1", "2026-10-01", "10", "c"]],
                     columns=[*fii.ID, "x"])
    assert list(fii.ultimo_informe(d)["x"]) == ["c"]


def test_imovel_de_trimestre_antigo_nao_conta(P):
    inf = informes(ativo={"Imoveis_Renda_Acabados": "90"}, imoveis=predios(3))
    inf["trimestral_geral"]["Data_Referencia"] = "2026-10-01"
    assert dourado(P, listados(), inf).iloc[0]["n_imoveis"] is None


def test_sem_informe_recente_o_fundo_continua_na_lista_sem_dados(P):
    for k in ({"data": "2025-06-01", "tri": "2025-04-01"}, {"cnpj": "99.999.999/0001-99"}):
        r = um(P, ativo={"CRI": "90"}, **k)
        assert r["ticker"] == "TEST11" and r["tipo_fii"] is None and r["tipo_motivo"] == "sem_dados_cvm" and r["patrimonio"] is None


def test_fundo_sem_ticker_fica_fora(P):
    l = pd.concat([listados(), listados(ticker=None, cnpj="2"), listados(ticker=" ", cnpj="3")])
    assert list(dourado(P, l, informes())["ticker"]) == ["TEST11"]


@pytest.mark.parametrize("categoria, tipo", [("FIAGRO", "agro"), ("FIAGRO-FII", "agro"), ("FI-INFRA", "infraestrutura")])
def test_categoria_da_b3_define_agro_e_infraestrutura(P, categoria, tipo):
    for k in ({"cnpj": "99.999.999/0001-99"}, {"ativo": {"CRI": "90"}}):  # sem informe na CVM e com composição
        r = um(P, listados(categoria=categoria), **k)
        assert (r["tipo_fii"], r["tipo_motivo"]) == (tipo, "categoria_b3")


@pytest.mark.parametrize("ticker, cnpj", [("TEST11", "2"), ("OUTR11", "100")])
def test_ticker_ou_cnpj_repetido_levanta(ticker, cnpj):
    with pytest.raises(FormatoInesperado, match="repetido"):
        fii.silver_fii(pd.concat([listados(), listados(ticker=ticker, cnpj=cnpj)]), informes(), HOJE)


# ---------- gold: cortes vêm de gold.parametros ----------
@pytest.mark.parametrize("chave, valor, k, campo, antes, depois", [
    ("fii_min_fundos_na_carteira", 11, {"ativo": {"FII": "90"}, "carteira": [{"Tipo": "FII", "CNPJ_Emissor": str(i)} for i in range(10)]},
     "tipo_fii", "fundo_de_fundos", None),
    ("fii_max_vacancia_confiavel", 1.0, {"imoveis": [{"Nome_Imovel": "A", "Endereco": "X", "Percentual_Vacancia": "0.9"}]},
     "vacancia", None, pytest.approx(0.9)),
    ("fii_min_receita_inquilino_unico", 0.2, {"imoveis": [{"Nome_Imovel": "A", "Endereco": "X"}],
     "inquilinos": [{"Nome_Imovel": "A", "Setor_Atuacao": "Varejo", "Percentual_Receita_Imovel": "0.3"}]}, "n_inquilinos", None, 1)])
def test_cortes_sao_parametros(P, chave, valor, k, campo, antes, depois):
    assert um(P, **k)[campo] == antes and um({**P, chave: valor}, **k)[campo] == depois


# ---------- veredito ----------
def _veredito(motor, linha):
    r = avaliar(dict(linha), *motor, 2026)
    return r, {x["regra_id"]: x for x in r["regras_disparadas"]}


def test_fundo_de_fundos_mostra_a_composicao_que_reprovou(P, motor):
    r, ids = _veredito(motor, um(P, ativo={"FII": "73", "CRI": "8"}, carteira=CARTEIRA))
    assert r["veredito"] == "nao_recomenda"
    assert "73% em cotas de FIIs; FIIs diferentes na carteira: 10." in ids["R44_FII_FUNDO_DE_FUNDOS"]["mensagem"]


def test_fundo_de_fundos_digitado_sem_composicao_diz_nao_informado(motor):
    _, ids = _veredito(motor, {"classe": "fii", "tipo_fii": "fundo_de_fundos"})
    assert "não informado em cotas de FIIs" in ids["R44_FII_FUNDO_DE_FUNDOS"]["mensagem"]


@pytest.mark.parametrize("tipo, veredito, dispara", [
    ("papel", "recomenda_com_condicao", False), ("infraestrutura", "recomenda_com_condicao", False),
    ("tijolo", "nao_recomenda", True), ("hibrido", "nao_recomenda", True), (None, "nao_recomenda", True)])
def test_inquilino_unico_nao_reprova_tipo_complementar(motor, tipo, veredito, dispara):
    r, ids = _veredito(motor, {"classe": "fii", "tipo_fii": tipo, "n_inquilinos": 1})
    assert r["veredito"] == veredito and ("R45_INQUILINO_UNICO" in ids) == dispara


# ---------- gravação ----------
PYTHON = {"STRING": str, "INT": int, "DOUBLE": float, "DATE": date, "TIMESTAMP": datetime}


def _confere_tipos(df, tabela):
    """O Spark recusa int em DOUBLE e float em INT: cada valor já sai do pandas no tipo do esquema."""
    esquema = [c.strip().split(" ") for c in ESQUEMAS[tabela][0].split(",")]
    assert list(df.columns) == [c for c, _ in esquema]
    for coluna, tipo in esquema:
        assert {type(_python(v)) for v in df[coluna]} <= {PYTHON[tipo], type(None)}, (tabela, coluna)


def test_tabelas_tem_as_colunas_e_os_tipos_do_esquema(P):
    inf = informes(ativo={"Imoveis_Renda_Acabados": "90"}, imoveis=predios(2), carteira=CARTEIRA, inquilinos=[setor("Varejo", "1")] * 2)
    l = pd.concat([listados(), listados(ticker="VAZI11", cnpj="7")])
    volta = {}
    for t, df in inf.items():
        b = fii.para_bronze(df.assign(fonte_url="u")).assign(ingerido_em=datetime(2026, 12, 12))
        _confere_tipos(b, f"bronze.cvm_fii_{t}")
        volta[t] = fii.de_bronze(t, b)
    _confere_tipos(l.assign(fonte_url="u", ingerido_em=datetime(2026, 12, 12)), "bronze.b3_fundos_listados")
    silver = fii.silver_fii(l, volta, HOJE)
    for nome, tabela in (("fii", "silver.fii"), ("imoveis", "silver.fii_imoveis"), ("inquilinos", "silver.fii_inquilinos")):
        _confere_tipos(silver[nome], tabela)
    # Com e sem mercado: o DY de um fundo e nada do outro.
    dy = pd.DataFrame([["TEST11", 10.0, date(2026, 12, 11), 3.0, 0.3, None]],
                      columns=["ticker", "preco", "data_ultimo_negocio", "proventos_12m", "dy_12m", "motivo_nulo"])
    _confere_tipos(mercado.com_mercado(fii.gold_fii(silver, P), dy, P), "gold.fii")


def test_checagens_reprovam_fonte_que_mudou(P):
    silver = fii.silver_fii(listados(), informes(ativo={"CRI": "90"}, imoveis=predios(1), inquilinos=[setor("Varejo", "1")], carteira=CARTEIRA), HOJE)
    assert dq.falhas(dq.checar_silver_fii(silver, HOJE)) == []
    vazio = fii.silver_fii(listados(), informes(cnpj="99.999.999/0001-99"), HOJE)
    assert {"data_informe_mensal_sem_dado", "atualizacao", "linhas"} <= {x["checagem"] for x in dq.falhas(dq.checar_silver_fii(vazio, HOJE))}
    faltando = {x["checagem"] for x in dq.falhas(dq.checar_gold_fii(fii.gold_fii(silver, P)))}
    assert "tipo_tijolo" in faltando and "tipo_papel" not in faltando


def test_baixar_informes_junta_os_dois_anos():
    pedidos = []

    def baixar(url):
        pedidos.append(url)
        return _zip("mensal" if "mensal" in url else "trimestral", ano=int(url[-8:-4]))
    d = fii.baixar_informes(baixar, HOJE)
    assert len(pedidos) == 4 and set(d) == set(fii.TABELAS) and all(len(x) == 2 for x in d.values())


def _zip(documento, tirar_coluna=None, tirar_tabela=None, ano=2026):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for t, (doc, arq, cols) in fii.TABELAS.items():
            if doc == documento and t != tirar_tabela:
                z.writestr(f"{arq}_{ano}.csv", ";".join(c for c in cols if c != tirar_coluna) + "\n" + ";".join(["x"] * len(cols)) + "\n")
    return b.getvalue()


def test_ler_informe():
    d = fii.ler_informe(_zip("trimestral"), "trimestral", 2026)
    assert set(d) == {t for t in fii.TABELAS if t.startswith("trimestral")} and all(len(x) == 1 for x in d.values())
    for ruim in (_zip("trimestral", tirar_coluna="Endereco"), _zip("trimestral", tirar_tabela="trimestral_imovel")):
        with pytest.raises(FormatoInesperado):
            fii.ler_informe(ruim, "trimestral", 2026)
