"""Yahoo (preço e proventos), DY nas duas bases e benchmark de mercado. Sem rede; símbolos fictícios."""
import io
import json
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd
import pytest
import requests

from etl.lib import dq, mercado, yahoo
from etl.lib.esquemas import ESQUEMAS
from etl.lib.fontes import FonteIndisponivel
from etl.lib.spark_io import _python
from etl.lib.transforma import FormatoInesperado, gold_benchmark_rentabilidade

HOJE = date(2026, 12, 12)
SEED = Path(__file__).resolve().parents[1] / "etl" / "seeds" / "ref_benchmarks.csv"


def _ts(d):
    return int(datetime(d.year, d.month, d.day, 13, tzinfo=timezone.utc).timestamp())


def _corpo(simbolo="TEST.SA", precos=(10.0, 11.0), dividendos=(), splits=(), **meta):
    dias = [date(2026, 12, 1 + i) for i in range(len(precos))]
    r = {"meta": {"symbol": simbolo, "currency": "BRL", "gmtoffset": -10800, **meta}, "timestamp": [_ts(d) for d in dias],
         "indicators": {"quote": [{"close": list(precos), "volume": [100] * len(precos)}], "adjclose": [{"adjclose": list(precos)}]},
         "events": {"dividends": {str(_ts(d)): {"date": _ts(d), "amount": v} for d, v in dividendos},
                    "splits": {str(_ts(d)): {"date": _ts(d), "numerator": n, "denominator": m} for d, n, m in splits}}}
    return json.dumps({"chart": {"result": [r], "error": None}}).encode()


class _Resposta:
    def __init__(self, status, corpo=b""):
        self.status_code, self.content, self.text = status, corpo, corpo.decode()


def _rede(*respostas):
    """Devolve as respostas em ordem (a última se repete); exceção na lista é levantada."""
    chamadas = []

    def get(url, **k):
        chamadas.append(url)
        r = respostas[min(len(chamadas), len(respostas)) - 1]
        if isinstance(r, Exception):
            raise r
        return r
    return get, chamadas


# ---------- leitura da resposta ----------
def test_interpreta_precos_proventos_e_desdobramento():
    d = yahoo.interpretar(_corpo(precos=(10.0, None, 12.0), dividendos=[(date(2026, 12, 3), 0.1)],
                                 splits=[(date(2026, 12, 2), 10, 1)]), "TEST.SA")
    assert d["precos"] == [(date(2026, 12, 1), 10.0, 10.0, 100.0), (date(2026, 12, 3), 12.0, 12.0, 100.0)]
    assert d["proventos"] == [(date(2026, 12, 3), 0.1)] and d["desdobramentos"] == [(date(2026, 12, 2), 10.0)]


@pytest.mark.parametrize("corpo", [b"", b"<html>", b"{}", b'{"chart": {"result": null}}', b'{"chart": {"result": [{}]}}',
                                   _corpo(simbolo="OUTRO.SA"), _corpo(currency="USD")])
def test_formato_inesperado(corpo):
    with pytest.raises(FormatoInesperado):
        yahoo.interpretar(corpo, "TEST.SA")


def test_pede_37_meses_sem_o_pregao_de_hoje():
    p = yahoo.parametros(HOJE)
    assert [datetime.fromtimestamp(p[k], timezone.utc).date() for k in ("period1", "period2")] == [date(2023, 11, 12), HOJE]


# ---------- tentativas, pausa e parada ----------
@pytest.mark.parametrize("respostas, resultado, chamadas", [
    ([_Resposta(200, _corpo())], yahoo.OK, 1),
    ([_Resposta(404)], yahoo.NAO_ENCONTRADO, 1),
    ([_Resposta(403)], yahoo.FALHA, 1),
    ([_Resposta(200, b"<html>")], yahoo.FALHA, 1),
    ([_Resposta(200, _corpo(precos=()))], yahoo.SEM_PREGAO, 1),
    ([_Resposta(429), requests.ConnectionError("x"), _Resposta(200, _corpo())], yahoo.OK, 3),
    ([_Resposta(503)], yahoo.FALHA, 4)])
def test_consulta_tenta_de_novo_so_quando_adianta(respostas, resultado, chamadas):
    get, feitas = _rede(*respostas)
    esperas = []
    r = yahoo.consultar("TEST.SA", HOJE, get, esperas.append)
    assert r["resultado"] == resultado and len(feitas) == chamadas and esperas == list(yahoo.ESPERAS_S[:chamadas - 1])
    assert (r["motivo"] is None) == (resultado == yahoo.OK)


def test_pausa_entre_simbolos_e_uma_chamada_por_simbolo():
    get, feitas = _rede(_Resposta(404))
    esperas = []
    yahoo.consultar_todos(["A.SA", "B.SA", "C.SA"], HOJE, get, esperas.append)
    assert len(feitas) == 3 and esperas == [yahoo.PAUSA_S] * 2


def test_falhas_seguidas_param_a_carga():
    get, feitas = _rede(requests.ConnectionError("sem rota"))
    with pytest.raises(FonteIndisponivel, match="sem rota"):
        yahoo.consultar_todos(["S"] * 50, HOJE, get, lambda s: None)
    assert len(feitas) == yahoo.MAX_FALHAS_SEGUIDAS * 4


@pytest.mark.parametrize("ok, desconhecidos, falhas, levanta", [
    (81, 19, 0, False), (60, 40, 0, False), (59, 41, 0, True), (95, 0, 5, False), (94, 0, 6, True), (0, 0, 0, True)])
def test_cobertura(ok, desconhecidos, falhas, levanta):
    r = [{"resultado": x, "motivo": "m"} for x, n in ((yahoo.OK, ok), (yahoo.NAO_ENCONTRADO, desconhecidos), (yahoo.FALHA, falhas))
         for _ in range(n)]
    if levanta:
        with pytest.raises(FonteIndisponivel):
            yahoo.exigir_cobertura(r)
    else:
        yahoo.exigir_cobertura(r)


# ---------- DY ----------
MESES = pd.period_range("2025-11", "2026-11", freq="M")


def _cvm(dy=0.01, vp=100.0, trocas=None):
    return pd.DataFrame([{"CNPJ_Fundo_Classe": "00.000.000/0001-00", "Data_Referencia": f"{m}-01", "Versao": "1",
                          "Percentual_Dividend_Yield_Mes": str((trocas or {}).get(str(m), dy)), "Valor_Patrimonial_Cotas": str(vp)}
                         for m in MESES[:-1]])


def _dy(preco=80.0, provento=1.0, inicio="2025-06-01", fim="2026-12-11", cvm=None, desd=(), volume=100.0, saltos=None, pagamentos=None):
    dias = [d.date() for d in pd.bdate_range(inicio, fim)]
    p = pd.DataFrame({"ticker": "TEST11", "data": dias, "fechamento": preco, "fechamento_ajustado": preco, "volume": volume})
    for d, v in (saltos or {}).items():
        p.loc[p["data"] >= d, "fechamento"] = v
    # Outro fundo sempre negociado: a data de referência é a da base, não a do fundo.
    outro = pd.DataFrame({"ticker": "OUTR11", "data": [date(2026, 12, 11)], "fechamento": 1.0, "fechamento_ajustado": 1.0, "volume": 1.0})
    ex = [d.date() for d in pd.date_range("2025-07-01", "2026-12-01", freq="BMS")] if pagamentos is None else pagamentos
    prov = pd.DataFrame({"ticker": "TEST11", "data_ex": ex, "valor": provento})
    des = pd.DataFrame(list(desd), columns=["data_ex", "valor"]).assign(ticker="TEST11")
    tk = pd.DataFrame([["TEST11", "00000000000100", "ok"], ["SEMP11", "2", "nao_encontrado"]], columns=["ticker", "cnpj", "resultado"])
    d = mercado.dividend_yield(tk, pd.concat([outro, p], ignore_index=True), prov, des, _cvm() if cvm is None else cvm).set_index("ticker")
    assert list(d.reset_index().columns) == mercado.DY
    return d


def test_dy_sobre_o_preco_e_comparacao_sobre_a_cota_patrimonial():
    """12 pagamentos de 1,00: 15% sobre o preço de 80 e 12% sobre a cota patrimonial de 100, igual à CVM."""
    r = _dy().loc["TEST11"]
    assert (r["pagamentos_12m"], r["proventos_12m"], r["preco"]) == (12, 12.0, 80.0)
    assert r["dy_12m"] == pytest.approx(0.15) and r["motivo_nulo"] is None
    assert r["dy_patrimonial"] == pytest.approx(0.12) == pytest.approx(r["dy_cvm"]) and r["comparacao_motivo"] is None
    assert r["comparacao_fim"] == date(2026, 10, 31)


@pytest.mark.parametrize("k, motivo", [
    ({"inicio": "2026-03-02"}, "menos_de_12_meses"),
    ({"fim": "2026-10-30"}, "sem_negocio_recente"),
    ({"volume": 0.0}, "sem_negocio_recente"),
    ({"pagamentos": []}, "sem_provento_na_fonte"),
    ({"pagamentos": [date(2025, 12, 11)]}, "sem_provento_na_fonte"),
    ({"saltos": {date(2026, 6, 1): 8.0}}, "salto_de_preco")])
def test_dy_nulo_tem_motivo(k, motivo):
    r = _dy(**k).loc["TEST11"]
    assert r["dy_12m"] is None and r["motivo_nulo"] == motivo


def test_salto_antigo_nao_anula_o_dy():
    assert _dy(saltos={date(2025, 8, 1): 8.0}).loc["TEST11", "dy_12m"] is not None


def test_fundo_sem_preco_continua_na_tabela():
    r = _dy().loc["SEMP11"]
    assert r["motivo_nulo"] == "sem_historico_de_preco" and r["dy_12m"] is None and r["preco"] is None


@pytest.mark.parametrize("cvm, motivo", [
    (_cvm(trocas={"2026-03": 0}), "dy_da_cvm_nao_preenchido"), (_cvm(dy=""), "dy_da_cvm_nao_preenchido"),
    (_cvm(trocas={"2026-03": 0.67}), "dy_da_cvm_fora_da_faixa"), (_cvm(trocas={"2026-03": -0.05}), "dy_da_cvm_fora_da_faixa"),
    (_cvm().iloc[3:], "dy_da_cvm_nao_preenchido"), (_cvm().iloc[:0], "sem_informe_cvm")])
def test_dy_da_cvm_ruim_nao_entra_na_comparacao_nem_afeta_a_resposta(cvm, motivo):
    r = _dy(cvm=cvm).loc["TEST11"]
    assert r["comparacao_motivo"] == motivo and r["dy_cvm"] is None and r["dy_12m"] == pytest.approx(0.15)


def test_cota_patrimonial_e_ajustada_pelo_desdobramento():
    """Desdobramento 10:1 em dezembro: o Yahoo já divide os proventos antigos por 10, e a cota da CVM não."""
    r = _dy(provento=0.1, preco=8.0, desd=[(date(2026, 12, 2), 10.0)]).loc["TEST11"]
    assert r["dy_patrimonial"] == pytest.approx(0.12)


# ---------- limpeza dos preços ----------
def _limpar(valores, proventos=()):
    dias = [d.date() for d in pd.bdate_range("2026-01-05", periods=len(valores))]
    p = pd.DataFrame({"simbolo": "S", "data": dias, "fechamento": valores, "fechamento_ajustado": -1.0, "volume": 1.0})
    e = pd.DataFrame([("S", dias[i], "provento", v) for i, v in proventos], columns=mercado.EVENTOS)
    return mercado.limpar_precos(p, e)


@pytest.mark.parametrize("valores, ficam", [
    ([110.0, 1.1, 1.1, 1.1, 109.0], [110.0, 109.0]),        # dividido por 100 durante 3 pregões
    ([10.0, 1000.0, 10.5], [10.0, 10.5]),
    ([100.0, 10.0, 10.0, 10.1], [100.0, 10.0, 10.0, 10.1]),  # não volta: mudança real ou desdobramento
    ([8.5, 17.0, 34.0, 11.4], [8.5, 17.0, 34.0, 11.4]),      # oscilação de fundo sem liquidez
    ([100.0, *[1.0] * 6, 100.0], [100.0, *[1.0] * 6, 100.0]),
    ([100.0, 1.0], [100.0, 1.0])])
def test_so_tira_pregao_com_erro_de_escala(valores, ficam):
    assert _limpar(valores)["fechamento"].tolist() == ficam


def test_ajuste_por_provento_e_recalculado():
    """Provento de 1,00 sobre 100: o retorno da véspera para a data ex fica zero quando o preço cai 1,00."""
    r = _limpar([100.0, 100.0, 99.0, 99.0], [(2, 1.0)])["fechamento_ajustado"].tolist()
    assert r == pytest.approx([99.0] * 4)
    # O preço errado na véspera não contamina a série.
    assert _limpar([100.0, 100.0, 1.0, 99.0], [(3, 1.0)])["fechamento_ajustado"].tolist() == pytest.approx([99.0] * 3)
    assert _limpar([10.0, 5.0], [(1, 12.0)])["fechamento_ajustado"].isna().tolist() == [True, False]


# ---------- benchmark e tabelas ----------
def _bronze():
    dias = [d.date() for d in pd.bdate_range("2023-11-13", "2026-12-11")]
    def r(s, f):
        return {"simbolo": s, "resultado": "ok", "motivo": None, "precos": [(d, f * (1 + i / 1000), f * (1 + i / 1000), 1.0) for i, d in enumerate(dias)],
                "proventos": [(dias[5], 0.5)], "desdobramentos": [(dias[6], 10.0)]}
    nada = {"simbolo": "SEMP11.SA", "resultado": "nao_encontrado", "motivo": "404", "precos": [], "proventos": [], "desdobramentos": []}
    return mercado.tabelas_bronze([r("BM.SA", 100), r("TEST11.SA", 10), nada],
                                  {"BM.SA": ("benchmark", "proxy"), "TEST11.SA": ("fii", "TEST11"), "SEMP11.SA": ("fii", "SEMP11")})


def test_benchmark_separado_dos_fiis():
    b = _bronze()
    bm = mercado.benchmarks_de_mercado(b["precos"], b["simbolos"])
    assert set(bm["benchmark"]) == {"proxy"} and bm["indice_acumulado"].iloc[0] == 1.0
    assert set(mercado.precos_por_chave(b["precos"], b["simbolos"], "fii", "ticker")["ticker"]) == {"TEST11"}
    rent = gold_benchmark_rentabilidade(bm)
    assert rent["rentabilidade"].notna().all() and rent["janela_meses"].tolist() == [12, 24, 36]


def test_seed_de_benchmarks():
    ref = mercado.ler_ref_benchmarks(SEED)
    assert (ref["classe"] == "fii").any()
    for ruim in ("benchmark,simbolo\na,b\n", "benchmark,simbolo,classe,descricao\n", "benchmark,simbolo,classe,descricao\na,,fii,x\n",
                 "benchmark,simbolo,classe,descricao\na,B,fii,x\na,C,fii,y\n"):
        with pytest.raises(FormatoInesperado):
            mercado.ler_ref_benchmarks(io.StringIO(ruim))


def test_colunas_e_tipos_do_esquema():
    tipos = {"STRING": str, "INT": int, "DOUBLE": float, "DATE": date, "TIMESTAMP": datetime}
    b = _bronze()
    bm = mercado.benchmarks_de_mercado(b["precos"], b["simbolos"])
    for tabela, df in (("bronze.yahoo_precos", b["precos"]), ("bronze.yahoo_eventos", b["eventos"]),
                       ("bronze.yahoo_simbolos", b["simbolos"].assign(fonte_url="u", ingerido_em=datetime(2026, 1, 1))),
                       ("silver.fii_precos", mercado.precos_por_chave(b["precos"], b["simbolos"], "fii", "ticker")),
                       ("silver.fii_proventos", mercado.eventos_por_ticker(b["eventos"], b["simbolos"], "provento")),
                       ("silver.fii_dy", _dy().reset_index()), ("gold.benchmarks_mercado", bm),
                       ("gold.benchmark_mercado_rentabilidade", gold_benchmark_rentabilidade(bm))):
        esquema = [c.strip().split(" ") for c in ESQUEMAS[tabela][0].split(",")]
        assert list(df.columns) == [c for c, _ in esquema], tabela
        for coluna, tipo in esquema:
            assert {type(_python(v)) for v in df[coluna]} <= {tipos[tipo], type(None)}, (tabela, coluna)


def test_checagens():
    b = _bronze()
    assert dq.falhas(dq.checar_yahoo(b["simbolos"])) == []
    sem = b["simbolos"].assign(resultado="falha")
    assert [x["checagem"] for x in dq.falhas(dq.checar_yahoo(sem))] == ["benchmark_sem_preco"]
    precos = mercado.precos_por_chave(b["precos"], b["simbolos"], "fii", "ticker")
    dy = _dy().reset_index()
    r = {x["checagem"]: x["resultado"] for x in dq.checar_mercado(precos, dy, HOJE, mercado.TOLERANCIA_DY)}
    assert r["dy_igual_ao_da_cvm"] == "OK" and r["dy_nulo"] == "AVISO" and "FALHA" not in r.values()
    assert dq.falhas(dq.checar_mercado(precos, dy.assign(motivo_nulo=None), HOJE, 0.01))
