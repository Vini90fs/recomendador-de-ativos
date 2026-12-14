"""Textos, fundamentos e séries do gráfico. Puro."""
from datetime import date

import pandas as pd

from src import apresentacao as ap


def historico(pontos, janelas=(), bench=None, periodicidade="diaria", nome="cdi"):
    df = lambda p: pd.DataFrame({"data": pd.to_datetime([d for d, _ in p]), "valor": [float(v) for _, v in p]})  # noqa: E731
    return {"pontos": df(pontos), "janelas": list(janelas), "benchmark": nome,
            "pontos_benchmark": df(bench).assign(periodicidade=periodicidade) if bench else pd.DataFrame(columns=["data", "valor"])}


CURTA = {"janela_meses": 12, "rentabilidade": None, "motivo_nulo": "historico_insuficiente", "data_ref": None, "data_inicio": None}


def test_series_comecam_em_zero_na_mesma_data():
    h = historico([("2025-12-30", 90), ("2026-01-02", 100), ("2026-01-05", 110)],
                  bench=[("2025-12-31", 2.0), ("2026-01-05", 2.2), ("2026-01-06", 9.9)])
    ativo, bench = ap.series(h, date(2026, 1, 2), date(2026, 1, 5))
    assert [round(x, 6) for x in ativo["retorno"]] == [0, 0.1] and [round(x, 6) for x in bench["retorno"]] == [0, 0.1]
    assert bench["data"].iloc[0] == ativo["data"].iloc[0]


def test_indice_mensal_so_vale_no_fim_do_mes():
    h = historico([("2026-01-10", 1), ("2026-03-10", 1)], periodicidade="mensal", nome="ipca",
                  bench=[("2025-12-01", 1.0), ("2026-01-01", 1.1), ("2026-02-01", 1.2), ("2026-03-01", 1.3)])
    _, b = ap.series(h, date(2026, 1, 10), date(2026, 3, 10))
    assert [f"{d:%d/%m}" for d in b["data"]] == ["10/01", "31/01", "28/02"]
    assert [round(x, 6) for x in b["retorno"]] == [0, 0.1, 0.2]


def test_benchmark_que_comeca_depois_do_ativo_nao_e_mostrado():
    h = historico([("2026-01-02", 1), ("2026-02-02", 2)], bench=[("2026-01-20", 1), ("2026-02-02", 2)])
    assert ap.series(h, date(2026, 1, 2), date(2026, 2, 2))[1].empty


def test_ativo_novo_mostra_desde_o_inicio_mas_nao_com_salto():
    normal = historico([("2026-01-02", 100), ("2026-01-05", 101)], [CURTA])
    assert list(ap.periodos(normal)) == ["Desde 02/01/2026"]
    assert ap.periodos(historico([("2026-01-02", 100), ("2026-01-05", 300)], [CURTA])) == {}
    outro = {**CURTA, "motivo_nulo": "sem_negocio_recente"}
    assert ap.periodos(historico([("2026-01-02", 100), ("2026-01-05", 101)], [outro])) == {}


def test_janela_nula_diz_o_motivo():
    linha = ap.tabela_janelas(historico([("2026-01-02", 1)], [CURTA]))[0]
    assert linha["Ativo"] == "sem cálculo" and "mais curto" in linha["Período ou motivo"]


def test_fundo_mostra_origem_da_classe_extrato_fic_publico_e_condominio():
    d = {"nome": "F", "classe_fundo": "di", "classe_fundo_origem": "denominacao", "eh_fic": True, "publico_alvo": "qualificado",
         "condominio": "fechado", "data_extrato": date(2024, 7, 8), "liquidez_dias": 30, "liquidez_tipo_dia": "corridos"}
    t = dict(ap.fundamentos({"caracteristicas": {"classe": "fundo", "eh_credito_privado": True}, "dados": d}))
    assert t["Classe"] == "DI (classificado pela denominação)" and t["Data do extrato do prazo de resgate"] == "08/07/2024"
    assert t["Investe por meio de outros fundos (FIC)"] == "Sim" and t["Público-alvo"] == "Qualificado"
    assert t["Crédito privado (pelo nome)"] == "Sim"
    assert t["Condomínio"].startswith("Fechado") and t["Prazo de resgate"] == "D+30 (dias corridos)"
    assert t["Patrimônio"] == "não informado"


def test_carteira_do_fii_nao_mostra_fatia_que_arredonda_para_zero():
    t = dict(ap.fundamentos({"caracteristicas": {"classe": "fii"},
                             "dados": {"nome": "F", "ticker": "ABCD11", "pct_tijolo": 0.82, "pct_papel": 0.001}}))
    assert t["Carteira"] == "82% em imóveis prontos"


def test_equivalente_diz_o_prazo_ou_que_a_aliquota_foi_suposta():
    base = {"percentual_cdi": 0.9, "percentual_cdi_bruto_equiv": 1.06, "aliquota_ir": 0.15, "anos_ate_vencimento": 3}
    assert "3 ano(s)" in ap.equivalente({**base, "aliquota_ir_suposta": False})["prazo"]
    assert "supus" in ap.equivalente({**base, "aliquota_ir_suposta": True, "anos_ate_vencimento": None})["prazo"]
    assert ap.equivalente({"percentual_cdi": 1.1}) is None and ap.equivalente({**base, "vencido": True}) is None


def test_numeros_em_portugues_e_texto_escapado():
    assert ap.reais(1234567.891) == "R$ 1.234.567,89" and ap.pct(0.0970, 2) == "9,70%"
    assert ap.taxa({"indexador": "ipca", "taxa": 0.065}) == "IPCA + 6,50% ao ano"
    assert ap.escapar("R$ [a](b)") == r"R\$ \[a\]\(b\)"


def test_tesouro_fora_da_base_mostra_o_emissor_e_nao_um_segmento_do_bcb():
    t = dict(ap.fundamentos({"nome": "Título X", "dados": None, "vencimento": None, "caracteristicas": {
        "classe": "tesouro", "emissor_segmento": "governo", "indexador": "ipca", "vencimento_ano": 2041, "isento_ir": False}}))
    assert t["Emissor"] == "Tesouro Nacional" and t["Título"] == "Título X" and t["Vencimento"] == "2041"
    assert not any("BCB" in k for k in t)


def test_tabela_contra_o_ipca_avisa_que_sao_meses_cheios():
    calculada = {"janela_meses": 12, "rentabilidade": 0.1, "rentabilidade_benchmark": 0.05, "motivo_nulo": None,
                 "data_inicio": date(2025, 12, 10), "data_ref": date(2026, 12, 10)}
    assert ap.tabela_janelas(historico([("2026-01-02", 1)], [calculada], nome="ipca"))[0]["IPCA (meses cheios)"] == "5,0%"
    assert "CDI" in ap.tabela_janelas(historico([("2026-01-02", 1)], [calculada]))[0]
