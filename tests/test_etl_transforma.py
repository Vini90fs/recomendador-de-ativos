"""Funções puras do ETL macro e Tesouro (etl/lib). Sem rede e sem Spark."""
import io
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from etl.lib import dq
from etl.lib.transforma import (FormatoInesperado, data_br, exigir_dados_na_janela, gold_benchmark_rentabilidade, gold_benchmarks,
                                gold_tesouro_historico, gold_tesouro_rentabilidade, gold_tesouro_titulos,
                                indice_acumulado, janelas, ler_ref_tesouro, nomes_titulos, numero, parse_sgs,
                                parse_tesouro_csv, rentabilidade, silver_indicadores, silver_tesouro)

SEEDS = Path(__file__).resolve().parents[1] / "etl" / "seeds"
CAB_TD = "Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;Taxa Venda Manha;PU Compra Manha;PU Venda Manha;PU Base Manha"


@pytest.fixture
def ref():
    return ler_ref_tesouro(SEEDS / "ref_tesouro_tipos.csv")


def _csv_td(linhas: list[str]) -> bytes:
    return ("\n".join([CAB_TD, *linhas]) + "\n").encode("utf-8")


# ---------------------------------------------------------------- SGS

def test_janelas_cobrem_intervalo_sem_sobreposicao():
    js = janelas(date(2016, 1, 1), date(2026, 12, 11), anos=5)
    assert js == [(date(2016, 1, 1), date(2020, 12, 31)), (date(2021, 1, 1), date(2025, 12, 31)),
                  (date(2026, 1, 1), date(2026, 12, 11))]


def test_janelas_rejeita_inicio_depois_do_fim():
    with pytest.raises(ValueError):
        janelas(date(2026, 1, 2), date(2026, 1, 1))


def test_parse_sgs_ok():
    assert parse_sgs(b'[{"data":"04/01/2016","valor":"0.052496"}]') == [{"data": "04/01/2016", "valor": "0.052496"}]


@pytest.mark.parametrize("corpo", [
    b'<html>erro</html>',
    b'{"error":"janela de no maximo 10 anos"}',
    b'[{"data":"04/01/2016"}]',
    b'[{"data":"04/01/2016","valor":"1","extra":1}]',
])
def test_parse_sgs_formato_inesperado(corpo):
    with pytest.raises(FormatoInesperado):
        parse_sgs(corpo)


def test_janela_do_sgs_sem_dados_falha():
    ini, fim = date(2016, 1, 1), date(2020, 12, 31)
    with pytest.raises(FormatoInesperado, match="cdi: nenhum dado na janela 2016-01-01 a 2020-12-31"):
        exigir_dados_na_janela(parse_sgs(b"[]"), "cdi", ini, fim)
    itens = [{"data": "04/01/2016", "valor": "1"}]
    assert exigir_dados_na_janela(itens, "cdi", ini, fim) == itens


def test_data_e_numero():
    assert data_br("04/01/2016") == date(2016, 1, 4)
    assert numero("0.052496", ".") == pytest.approx(0.052496)
    assert numero("20487,74", ",") == pytest.approx(20487.74)
    assert numero("-1,78", ",") == pytest.approx(-1.78)
    for ruim, dec in [("2016-01-04", None), ("1.234,56", ","), ("0,05", "."), ("", ".")]:
        with pytest.raises(FormatoInesperado):
            data_br(ruim) if dec is None else numero(ruim, dec)


def test_silver_indicadores_fracao_e_dedup():
    bronze = pd.DataFrame({
        "indicador": ["cdi", "cdi", "cdi"], "periodicidade": ["diaria"] * 3,
        "data": ["05/01/2016", "04/01/2016", "04/01/2016"], "valor": ["0.05", "0.052496", "0.052496"],
        "codigo_sgs": [12] * 3,
    })
    s = silver_indicadores(bronze)
    assert list(s["data"]) == [date(2016, 1, 4), date(2016, 1, 5)]
    assert s["valor"].iloc[0] == pytest.approx(0.00052496)


def test_silver_indicadores_vazia_falha():
    with pytest.raises(FormatoInesperado):
        silver_indicadores(pd.DataFrame(columns=["indicador", "periodicidade", "data", "valor"]))


# ---------------------------------------------------------------- Tesouro

def test_parse_tesouro_renomeia_e_mantem_texto():
    df = parse_tesouro_csv(_csv_td(["Tesouro Selic;01/03/2027;10/12/2026;0,06;0,07;20487,74;20476,80;20476,80"]))
    assert df.loc[0, "pu_base_manha"] == "20476,80"
    assert df.loc[0, "tipo_titulo"] == "Tesouro Selic"


def test_parse_tesouro_cabecalho_mudou_falha():
    with pytest.raises(FormatoInesperado):
        parse_tesouro_csv(b"Tipo;Vencimento\nx;y\n")


def test_ref_tesouro_cobre_tipos_conhecidos(ref):
    assert len(ref) == 8
    assert set(ref["indexador"]) <= {"selic", "prefixado", "ipca", "igpm"}
    assert not ref.set_index("tipo_titulo").loc["Tesouro IPCA+", "paga_cupom"]
    assert ref["paga_cupom"][ref["tipo_titulo"].str.contains("Juros Semestrais")].all()


def test_parse_tesouro_so_cabecalho_falha():
    with pytest.raises(FormatoInesperado, match="sem linhas"):
        parse_tesouro_csv(_csv_td([]))


CAB_REF = "tipo_titulo,tipo,classe,emissor,emissor_segmento,isento_ir,indexador,paga_cupom,benchmark"
LINHA_REF = "Tipo A,tipo_a,tesouro,Emissor,governo,false,ipca,false,ipca"


def _ref(*linhas, cab=CAB_REF):
    return ler_ref_tesouro(io.StringIO("\n".join([cab, *linhas]) + "\n"))


def test_ref_tesouro_minimo_valido():
    assert len(_ref(LINHA_REF)) == 1


@pytest.mark.parametrize("linhas, cab, trecho", [
    ([LINHA_REF], CAB_REF.replace("indexador", "outro"), "colunas"),
    ([LINHA_REF, LINHA_REF], CAB_REF, "repetido"),
    ([LINHA_REF.replace("false,ipca", "talvez,ipca", 1)], CAB_REF, "true/false"),
    (["Tipo A,tipo_a,tesouro,Emissor,governo,false,,false,ipca"], CAB_REF, "indexador vazio"),
    (["Tipo A,tipo_a,tesouro,Emissor,,false,ipca,false,ipca"], CAB_REF, "emissor_segmento vazio"),
])
def test_ref_tesouro_invalida_falha(linhas, cab, trecho):
    with pytest.raises(FormatoInesperado, match=trecho):
        _ref(*linhas, cab=cab)


def test_benchmark_do_seed_sem_serie_falha(ref):
    s = _silver_exemplo(ref)
    ref_ruim = ref.assign(benchmark="nao_existe")
    inicio = date(2016, 1, 1)
    titulos, hist = gold_tesouro_titulos(s, ref_ruim, inicio), gold_tesouro_historico(s, ref_ruim, inicio)
    bms = gold_benchmarks(pd.DataFrame({"indicador": ["ipca"], "periodicidade": ["mensal"],
                                        "data": [date(2026, 11, 1)], "valor": [0.01]}), inicio)
    with pytest.raises(FormatoInesperado, match="nao_existe"):
        gold_tesouro_rentabilidade(hist, titulos, bms)


@pytest.mark.parametrize("taxa, pu_compra, esperado", [
    ("0,00", "100,00", True),   # pós-fixado sem ágio: à venda
    ("-0,01", "100,00", True),
    ("0,00", "0,00", False),
    ("6,00", "0,00", False),
])
def test_em_oferta_depende_do_pu_de_compra(ref, taxa, pu_compra, esperado):
    linha = f"Tesouro Selic;01/03/2029;10/12/2026;{taxa};0,05;{pu_compra};99,00;99,00"
    t = gold_tesouro_titulos(silver_tesouro(parse_tesouro_csv(_csv_td([linha])), ref), ref, date(2016, 1, 1))
    assert bool(t.loc[0, "em_oferta"]) is esperado


@pytest.mark.parametrize("indexador, ativo, checagem", [
    ("", True, "indexador_ausente"), (None, True, "indexador_ausente"), ("ipca", False, "titulos_ativos"),
])
def test_checar_titulos_falha(indexador, ativo, checagem):
    t = pd.DataFrame({"titulo": ["A"], "indexador": [indexador], "ativo": [ativo]})
    assert [x["checagem"] for x in dq.falhas(dq.checar_tesouro_titulos(t))] == [checagem]


def test_silver_tesouro_tipo_desconhecido_falha(ref):
    bronze = parse_tesouro_csv(_csv_td(["Tesouro Novo+;01/03/2027;10/12/2026;0,06;0,07;1,0;1,0;1,0"]))
    with pytest.raises(FormatoInesperado, match="Tesouro Novo"):
        silver_tesouro(bronze, ref)


def _silver_exemplo(ref):
    linhas = []
    # IPCA+ sem cupom: 3 anos de histórico, PU subindo 10% ao ano
    for ano, pu in [(2023, 1000.0), (2024, 1100.0), (2025, 1210.0), (2026, 1331.0)]:
        linhas.append(f"Tesouro IPCA+;15/05/2035;10/12/{ano};6,50;6,62;{pu:.2f};{pu:.2f};{pu:.2f}".replace(".", ","))
    # Juros semestrais: só ano atual
    linhas.append("Tesouro IPCA+ com Juros Semestrais;15/08/2040;10/12/2026;6,40;6,52;4000,00;3990,00;3990,00")
    # Título vencido (não aparece na última data)
    linhas.append("Tesouro Prefixado;01/01/2025;10/12/2024;10,00;10,10;900,00;899,00;899,00")
    # duplicata exata
    linhas.append("Tesouro Prefixado;01/01/2025;10/12/2024;10,00;10,10;900,00;899,00;899,00")
    return silver_tesouro(parse_tesouro_csv(_csv_td(linhas)), ref)


def test_silver_tesouro_tipado_e_dedup(ref):
    s = _silver_exemplo(ref)
    assert len(s) == 6
    assert s["taxa_compra"].iloc[0] == pytest.approx(0.065)
    assert dq.duplicidade("t", s, ["tipo_titulo", "vencimento", "data_base"], dq.FALHA)["resultado"] == dq.OK


def test_gold_titulos_ultima_cotacao_ativo_e_caracteristicas(ref):
    s = _silver_exemplo(ref)
    t = gold_tesouro_titulos(s, ref, date(2016, 1, 1)).set_index("titulo")
    ipca = t.loc["Tesouro IPCA+ 2035"]
    assert ipca["data_ref"] == date(2026, 12, 10) and ipca["pu_base"] == pytest.approx(1331.0)
    assert ipca["ativo"] and ipca["em_oferta"] and ipca["indexador"] == "ipca" and ipca["vencimento_ano"] == 2035
    assert ipca["classe"] == "tesouro" and ipca["emissor_segmento"] == "governo"
    assert not t.loc["Tesouro Prefixado 2025"]["ativo"]


def test_gold_historico_respeita_data_inicio(ref):
    h = gold_tesouro_historico(_silver_exemplo(ref), ref, date(2024, 1, 1))
    assert h["data_base"].min() == date(2024, 12, 10)


# ---------------------------------------------------------------- índices e rentabilidade

def test_indice_acumulado():
    s = indice_acumulado(pd.DataFrame({"data": [date(2026, 2, 1), date(2026, 1, 1)], "valor": [0.02, 0.01]}))
    assert list(s["indice_acumulado"]) == pytest.approx([1.01, 1.01 * 1.02])


def test_rentabilidade_janela_e_historico_curto():
    datas = pd.Series([date(2024, 12, 10), date(2025, 12, 10), date(2026, 12, 10)])
    valores = pd.Series([100.0, 110.0, 121.0])
    r = rentabilidade(datas, valores, date(2026, 12, 10), 12, 5)
    assert r["rentabilidade"] == pytest.approx(0.10) and r["data_inicio"] == date(2025, 12, 10)
    assert rentabilidade(datas, valores, date(2026, 12, 10), 24, 5)["rentabilidade"] == pytest.approx(0.21)
    assert rentabilidade(datas, valores, date(2026, 12, 10), 36, 5) is None


@pytest.mark.parametrize("dia_inicio, esperado", [(5, pytest.approx(0.10)), (4, None)])
def test_rentabilidade_tolerancia_no_inicio_da_janela(dia_inicio, esperado):
    # alvo = 10/12/2025: ponto a 5 dias serve, a 6 dias a janela seria maior que a anunciada
    datas = pd.Series([date(2025, 12, dia_inicio), date(2026, 12, 10)])
    r = rentabilidade(datas, pd.Series([100.0, 110.0]), date(2026, 12, 10), 12, 5)
    assert (r and r["rentabilidade"]) == esperado


def test_benchmark_mensal_com_mes_faltando_no_inicio():
    meses = [d for d in pd.date_range("2025-01-01", "2026-11-01", freq="MS").date]
    def rent(faltando):
        ind = pd.DataFrame({"indicador": "ipca", "periodicidade": "mensal",
                            "data": [d for d in meses if d not in faltando], "valor": 0.01})
        return gold_benchmark_rentabilidade(gold_benchmarks(ind, date(2016, 1, 1))).set_index("janela_meses")
    assert pd.notna(rent([date(2025, 11, 1)]).loc[12, "rentabilidade"])  # ponto anterior a 31 dias
    assert pd.isna(rent([date(2025, 11, 1), date(2025, 10, 1)]).loc[12, "rentabilidade"])


def test_gold_tesouro_rentabilidade_buraco_tem_motivo_proprio(ref):
    linhas = [f"Tesouro Prefixado;01/01/2031;{d};10,00;10,10;{pu},00;{pu},00;{pu},00"
              for d, pu in [("10/01/2025", 500), ("10/12/2026", 700)]]
    s = silver_tesouro(parse_tesouro_csv(_csv_td(linhas)), ref)
    inicio = date(2016, 1, 1)
    dias = pd.date_range("2023-01-02", "2026-12-10", freq="D").date
    bms = gold_benchmarks(pd.DataFrame({"indicador": "cdi", "periodicidade": "diaria", "data": dias,
                                        "valor": 0.0001}), inicio)
    r = gold_tesouro_rentabilidade(gold_tesouro_historico(s, ref, inicio), gold_tesouro_titulos(s, ref, inicio), bms)
    assert r["rentabilidade"].isna().all() and r["rentabilidade_benchmark"].notna().all()
    assert list(r["motivo_nulo"]) == ["buraco_no_inicio_da_janela", "historico_insuficiente", "historico_insuficiente"]


def test_gold_benchmarks_e_rentabilidade_mensal():
    meses = pd.date_range("2023-01-01", "2026-11-01", freq="MS").date
    ind = pd.DataFrame({"indicador": "ipca", "periodicidade": "mensal", "data": meses, "valor": 0.01})
    b = gold_benchmarks(ind, date(2016, 1, 1))
    r = gold_benchmark_rentabilidade(b).set_index("janela_meses")
    assert r.loc[12, "rentabilidade"] == pytest.approx(1.01 ** 12 - 1)
    assert r.loc[36, "rentabilidade"] == pytest.approx(1.01 ** 36 - 1)


def test_gold_tesouro_rentabilidade_null_para_cupom_e_historico_curto(ref):
    s = _silver_exemplo(ref)
    titulos = gold_tesouro_titulos(s, ref, date(2016, 1, 1))
    hist = gold_tesouro_historico(s, ref, date(2016, 1, 1))
    meses = pd.date_range("2022-01-01", "2026-11-01", freq="MS").date
    bms = gold_benchmarks(pd.DataFrame({"indicador": "ipca", "periodicidade": "mensal", "data": meses,
                                        "valor": 0.005}), date(2016, 1, 1))
    r = gold_tesouro_rentabilidade(hist, titulos, bms).set_index(["titulo", "janela_meses"])
    assert r.loc[("Tesouro IPCA+ 2035", 12), "rentabilidade"] == pytest.approx(0.10)
    assert r.loc[("Tesouro IPCA+ 2035", 36), "rentabilidade"] == pytest.approx(0.331)
    assert r.loc[("Tesouro IPCA+ 2035", 12), "rentabilidade_benchmark"] == pytest.approx(1.005 ** 12 - 1)
    cupom = r.loc[("Tesouro IPCA+ com Juros Semestrais 2040", 12)]
    assert pd.isna(cupom["rentabilidade"]) and cupom["motivo_nulo"] == "paga_cupom"
    assert ("Tesouro Prefixado 2025", 12) not in r.index  # vencido: fora da rentabilidade


# ---------------------------------------------------------------- qualidade

def test_buracos_diarios_e_meses_faltando():
    datas = [date(2026, 2, 13), date(2026, 2, 18), date(2026, 3, 2)]
    assert dq.buracos_diarios(datas, 5) == [(date(2026, 2, 18), date(2026, 3, 2), 12)]
    assert dq.meses_faltando([date(2026, 1, 1), date(2026, 4, 1)]) == ["2026-02", "2026-03"]


def test_checar_indicadores_classifica():
    datas = pd.date_range("2026-11-02", "2026-12-10", freq="B").date
    cdi = pd.DataFrame({"indicador": "cdi", "periodicidade": "diaria", "data": datas, "valor": 0.0004})
    cdi.loc[3, "valor"] = 0.0
    ipca = pd.DataFrame({"indicador": "ipca", "periodicidade": "mensal",
                         "data": [date(2026, 9, 1), date(2026, 11, 1)], "valor": [-0.001, 0.003]})
    linhas = {x["checagem"]: x for x in dq.checar_indicadores(pd.concat([cdi, ipca]), date(2026, 12, 11), date(2026, 11, 1))}
    assert linhas["cdi_zerado_ou_negativo"]["resultado"] == dq.FALHA
    assert linhas["ipca_negativo"]["resultado"] == dq.AVISO
    assert linhas["ipca_buracos"]["detalhe"] == "2026-10"
    assert linhas["cdi_buracos"]["resultado"] == dq.OK
    with pytest.raises(dq.QualidadeReprovada, match="cdi_zerado"):
        dq.exigir_sem_falha(list(linhas.values()))


@pytest.mark.parametrize("periodicidade, primeiro, esperado", [
    ("diaria", date(2016, 1, 4), dq.OK), ("diaria", date(2016, 1, 6), dq.OK), ("diaria", date(2016, 1, 7), dq.AVISO),
    ("diaria", date(2021, 1, 4), dq.AVISO), ("mensal", date(2016, 2, 1), dq.OK), ("mensal", date(2016, 3, 1), dq.AVISO),
])
def test_checar_inicio_da_serie(periodicidade, primeiro, esperado):
    s = pd.DataFrame({"indicador": ["x"], "periodicidade": [periodicidade], "data": [primeiro], "valor": [0.01]})
    linhas = {x["checagem"]: x["resultado"] for x in dq.checar_indicadores(s, primeiro, date(2016, 1, 1))}
    assert linhas["x_inicio"] == esperado


@pytest.mark.parametrize("hoje, esperado", [(date(2026, 12, 20), dq.OK), (date(2026, 12, 21), dq.AVISO)])
def test_checar_tesouro_parado(ref, hoje, esperado):
    linhas = {x["checagem"]: x["resultado"] for x in dq.checar_tesouro_silver(_silver_exemplo(ref), hoje)}
    assert linhas["atualizacao"] == esperado


def test_checar_historico_pu_zero_e_duplicata_falham():
    h = pd.DataFrame({"titulo": ["A", "A"], "data_base": [date(2026, 1, 2)] * 2, "pu_base": [0.0, 10.0]})
    res = {x["checagem"]: x["resultado"] for x in dq.checar_tesouro_historico(h)}
    assert res["pu_base_zerado_ou_negativo"] == dq.FALHA
    assert res["duplicidade_chave_titulo_data_base"] == dq.FALHA


def test_checar_historico_buraco_so_em_um_titulo():
    dias = list(pd.date_range("2026-01-01", "2026-01-20", freq="D").date)
    h = pd.DataFrame({"titulo": ["A"] * 20 + ["B"] * 2, "data_base": dias + [dias[0], dias[-1]], "pu_base": 1.0})
    res = {x["checagem"]: x for x in dq.checar_tesouro_historico(h)}
    assert res["buracos_data_base"]["resultado"] == dq.OK  # no conjunto não aparece
    assert res["buracos_por_titulo"]["resultado"] == dq.AVISO and res["buracos_por_titulo"]["valor"] == 1


def _rent(**kw):
    base = {"titulo": ["A", "B"], "rentabilidade": [0.1, None], "motivo_nulo": [None, "paga_cupom"],
            "benchmark": ["cdi", None], "rentabilidade_benchmark": [0.1, None]}
    return pd.DataFrame({**base, **kw})


@pytest.mark.parametrize("df, checagem, esperado", [
    (_rent(), "rentabilidade_nula", dq.OK),
    (_rent(motivo_nulo=[None, None]), "rentabilidade_nula", dq.FALHA),
    (_rent(rentabilidade=[None, None], motivo_nulo=["x", "x"]), "rentabilidade_nula", dq.AVISO),
    (_rent(), "benchmark_ausente", dq.OK),
    (_rent(rentabilidade_benchmark=[None, None]), "benchmark_ausente", dq.FALHA),
    (pd.DataFrame({"titulo": ["cdi"], "rentabilidade": [None]}), "rentabilidade_nula", dq.FALHA),
])
def test_checar_rentabilidade(df, checagem, esperado):
    res = {x["checagem"]: x["resultado"] for x in dq.checar_rentabilidade(df, ["titulo"], "t")}
    assert res[checagem] == esperado


def test_checar_benchmarks_e_tabela_vazia_falham():
    b = pd.DataFrame({"benchmark": ["cdi", "cdi"], "data": [date(2026, 1, 2)] * 2, "indice_acumulado": [0.0, 1.0]})
    assert {x["checagem"] for x in dq.falhas(dq.checar_benchmarks(b))} == {
        "indice_zerado_ou_negativo", "duplicidade_chave_benchmark_data"}
    assert [x["checagem"] for x in dq.falhas(dq.checar_benchmarks(b.iloc[0:0]))] == ["linhas"]


def test_nomes_titulos_desambigua_mesmo_ano():
    pares = pd.DataFrame({"tipo_titulo": ["Tesouro Prefixado"] * 3,
                          "vencimento": [date(2009, 1, 1), date(2009, 7, 1), date(2010, 1, 1)]})
    assert list(nomes_titulos(pares)["titulo"]) == [
        "Tesouro Prefixado 01/01/2009", "Tesouro Prefixado 01/07/2009", "Tesouro Prefixado 2010"]
