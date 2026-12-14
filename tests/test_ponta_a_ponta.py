"""Ponta a ponta: texto -> características -> veredito, com as regras reais dos seeds e base SIMULADA.

As 23 entradas inéditas foram escritas ANTES do parser (13/12/2026), para ele não ser feito sob medida para elas.
Bancos, fundos e tickers abaixo são fictícios: os números não afirmam nada sobre ativos reais.

Duas provas por entrada:
1. o gabarito é coerente: as características esperadas, no motor, dão o veredito esperado;
2. o parser chega nessas características a partir do texto.
"""
from datetime import date

import pytest

from etl.lib.fundos import ler_ref_termos
from src.analise import analisar
from src.engine import avaliar
from tests.conftest import SEEDS

HOJE = date(2026, 12, 13)
_REF = ler_ref_termos(SEEDS / "ref_termos_busca.csv")
EXPANSOES = dict(zip(_REF["termo"], _REF["expansao"]))

# ------------------------------------------------------------------ base simulada (formato das tabelas gold)

EMISSORES = [
    {"cnpj_raiz": "90000001", "nome": "BANCO AURORA S.A.", "nome_busca": "BANCO AURORA S A",
     "aliases": "AURORA|BANCO AURORA", "emissor_segmento": "S1"},
    {"cnpj_raiz": "90000002", "nome": "BANCO CERRADO S.A.", "nome_busca": "BANCO CERRADO S A",
     "aliases": "BANCO CERRADO|CERRADO", "emissor_segmento": "S3"},
    {"cnpj_raiz": "90000006", "nome": "BANCO HORIZONTE COMERCIAL S.A.", "nome_busca": "BANCO HORIZONTE COMERCIAL S A",
     "aliases": None, "emissor_segmento": "S1"},
    {"cnpj_raiz": "90000007", "nome": "BANCO HORIZONTE DO SUL S.A.", "nome_busca": "BANCO HORIZONTE DO SUL S A",
     "aliases": None, "emissor_segmento": "S4"},
]
TESOURO = [
    {"tipo_titulo": tipo_titulo, "vencimento": venc, "vencimento_ano": venc.year, "tipo": tipo, "classe": "tesouro",
     "emissor": "Tesouro Nacional", "emissor_segmento": "governo", "isento_ir": False, "indexador": indexador}
    for tipo_titulo, tipo, indexador, venc in [
        ("Tesouro IPCA+", "tesouro_ipca", "ipca", date(2032, 8, 15)),
        ("Tesouro IPCA+ com Juros Semestrais", "tesouro_ipca_juros_semestrais", "ipca", date(2032, 8, 15)),
        ("Tesouro Selic", "tesouro_selic", "selic", date(2028, 3, 1)),
    ]
]
FIIS = [
    {"ticker": "ZQTJ11", "cnpj": "90000003000100", "nome": "FII GALPOES SIMULADOS", "nome_busca": "FII GALPOES SIMULADOS",
     "classe": "fii", "tipo_fii": "tijolo", "n_imoveis": 14, "n_inquilinos": 33, "n_regioes": 6, "cotistas": 1000},
]
FUNDOS = [
    {"fundo_id": "90000004000100", "cnpj": "90000004000100", "nome": "HORIZONTE FI RF CREDITO PRIVADO",
     "nome_busca": "HORIZONTE RENDA FIXA CREDITO PRIVADO", "classe": "fundo", "classe_fundo": "renda_fixa",
     "eh_fic": False, "publico_alvo": "geral", "liquidez_dias": 30, "historico_anos": 8.0, "rentab_vs_cdi_12m": 1.08,
     "emissor_segmento": "S1", "gestor_segmento": None, "cotistas": 9000},
    {"fundo_id": "90000005000100", "cnpj": "90000005000100", "nome": "HORIZONTE PLUS FI RF CREDITO PRIVADO",
     "nome_busca": "HORIZONTE PLUS RENDA FIXA CREDITO PRIVADO", "classe": "fundo", "classe_fundo": "renda_fixa",
     "eh_fic": False, "publico_alvo": "geral", "liquidez_dias": 1, "historico_anos": 2.0, "rentab_vs_cdi_12m": 1.02,
     "emissor_segmento": "S1", "gestor_segmento": None, "cotistas": 300},
]

# ------------------------------------------------------------------ 23 entradas inéditas

CDB = {"classe": "renda_fixa_bancaria", "tipo": "cdb", "isento_ir": False, "fonte_dados": "texto"}
ISENTO = {"classe": "renda_fixa_bancaria", "isento_ir": True, "indexador": "cdi", "fonte_dados": "texto"}
TD = {"classe": "tesouro", "emissor_segmento": "governo", "isento_ir": False}


def _e(id_, texto, car, veredito, regra=None, status="identificado", objetivo=None, escolha=None):
    """regra: uma que precisa disparar. objetivo: trecho do objetivo. escolha: posição escolhida na lista."""
    return {"id": id_, "texto": texto, "car": car, "veredito": veredito, "regra": regra, "status": status,
            "objetivo": objetivo, "escolha": escolha}


INEDITAS = [
    _e("01_cdb_reserva", "cdb do aurora 102% cdi com liquidez diaria pra reserva de emergência",
       {**CDB, "emissor_segmento": "S1", "indexador": "cdi", "percentual_cdi": 1.02, "liquidez_dias": 0,
        "prazo_objetivo_anos": 0},
       "recomenda_com_condicao", "R42_RESERVA_CDB", objetivo="reserva de emergência"),
    _e("02_lci_banco_medio", "LCI Banco Cerrado 97 do CDI venc 03/2029",
       {**ISENTO, "tipo": "lci", "emissor_segmento": "S3", "percentual_cdi": 0.97, "vencimento_ano": 2029},
       "nao_recomenda", "R43_FGC_NAO_E_CARTA_BRANCA"),
    _e("03_lca_equivalente_bruto", "vence em 15/08/2029, lca aurora, 88% do cdi",
       {**ISENTO, "tipo": "lca", "emissor_segmento": "S1", "percentual_cdi": 0.88, "vencimento_ano": 2029,
        "vencido": False},
       "recomenda", "R43_ISENTO_EQUIVALENTE_BRUTO", objetivo="varal de vencimentos"),
    _e("04_lci_abaixo_do_piso", "LCI AURORA 74% CDI 2029",
       {**ISENTO, "tipo": "lci", "emissor_segmento": "S1", "percentual_cdi": 0.74, "vencimento_ano": 2029},
       "recomenda_com_condicao", "R43_PISO_CDI_BANCARIA_ISENTO", objetivo="varal de vencimentos"),
    _e("05_desconhecido_com_distribuidor", "CDB Banco Xablau 125% do CDI 2028 pela Aurora",
       {**CDB, "emissor_segmento": None, "indexador": "cdi", "percentual_cdi": 1.25, "vencimento_ano": 2028},
       "nao_recomenda", "R43_FGC_EMISSOR_SEM_DADOS"),
    _e("06_cdb_ipca", "cdb aurora IPCA + 6,8% 2030",
       {**CDB, "emissor_segmento": "S1", "indexador": "ipca", "taxa": 0.068, "vencimento_ano": 2030},
       "nao_recomenda", "R43_PRE_IPCA_VIA_TESOURO"),
    _e("07_vencido_no_ano", "CDB Aurora 105% CDI vencimento 10/03/2026",
       {**CDB, "emissor_segmento": "S1", "indexador": "cdi", "percentual_cdi": 1.05, "vencimento_ano": 2026,
        "vencido": True},
       "nao_recomenda", "R43_TITULO_VENCIDO"),
    _e("08_sem_sentido", "asdf qwerty blablabla", {}, None, status="nao_identificado"),
    _e("09_sigla_tesouro", "ntn-b principal 2032",
       {**TD, "tipo": "tesouro_ipca", "indexador": "ipca", "vencimento_ano": 2032, "vencido": False,
        "fonte_dados": "base"},
       "recomenda", "R43_IPCA_LONGO_PRAZO", objetivo="varal de vencimentos"),
    _e("10_tesouro_fora_da_base", "Tesouro IPCA+ 2037",
       {**TD, "tipo": "tesouro_ipca", "indexador": "ipca", "vencimento_ano": 2037, "fonte_dados": "texto"},
       "recomenda_com_condicao", "R43_TESOURO_FORA_DA_BASE", objetivo="varal de vencimentos"),
    _e("11_tesouro_depois_do_objetivo", "TESOURO SELIC 2028 objetivo em 1 ano",
       {**TD, "tipo": "tesouro_selic", "indexador": "selic", "vencimento_ano": 2028, "vencido": False,
        "prazo_objetivo_anos": 1, "fonte_dados": "base"},
       "nao_recomenda", "R43_VENCE_DEPOIS_DO_OBJETIVO"),
    _e("12_debenture_incentivada", "debenture incentivada da Energia Boreal ipca+7,2% 2033",
       {"classe": "credito_privado", "tipo": "debenture", "isento_ir": True, "indexador": "ipca", "taxa": 0.072,
        "vencimento_ano": 2033, "emissor_segmento": None, "fonte_dados": "texto"},
       "nao_recomenda", "R43_CREDITO_PRIVADO_SEM_DADOS"),
    _e("13_coe", "COE bolsa americana capital protegido 5 anos",
       {"classe": "estruturado", "tipo": "coe", "fonte_dados": "texto"}, "nao_recomenda", "R44_FUNDOS_EXCLUIDOS"),
    _e("14_emissor_ambiguo", "CDB Banco Horizonte 110% CDI 2028",
       {**CDB, "indexador": "cdi", "percentual_cdi": 1.10, "vencimento_ano": 2028}, None, status="escolher"),
    _e("15_previdencia", "VGBL para aposentadoria",
       {"classe": "previdencia", "tipo": "vgbl", "fonte_dados": "texto"},
       "recomenda_com_condicao", "R41_PREVIDENCIA", objetivo="aposentadoria"),
    _e("16_dolar", "quero comprar dólar",
       {"classe": "dolar", "fonte_dados": "texto"}, "recomenda_com_condicao", "R41_DOLAR", objetivo="dólar"),
    _e("17_fii_da_base", "o que acha de zqtj11?",
       {"classe": "fii", "tipo_fii": "tijolo", "n_imoveis": 14, "n_inquilinos": 33, "n_regioes": 6,
        "fonte_dados": "base"},
       "recomenda", "R45_MULTI_MULTI_MULTI", objetivo="aposentadoria"),
    _e("18_final_11_fora_da_base", "WXKY11", {"classe": None, "tipo_fii": None}, "sem_regra_aplicavel"),
    _e("19_acao_prazo_curto", "qwrt3 para usar daqui a 3 anos",
       {"classe": "acao", "prazo_objetivo_anos": 3, "fonte_dados": "texto"}, "nao_recomenda", "R41_RV_PRAZO_CURTO"),
    _e("20_fundo_com_varios_candidatos", "fundo Horizonte crédito privado",
       {"classe": "fundo", "classe_fundo": "renda_fixa", "eh_fic": False, "publico_alvo": "geral",
        "liquidez_dias": 30, "historico_anos": 8.0, "rentab_vs_cdi_12m": 1.08, "emissor_segmento": "S1",
        "fonte_dados": "base"},
       "recomenda_com_condicao", "R44_FUNDO_RF_ACIMA_DO_PISO", status="escolher", objetivo="varal de vencimentos",
       escolha=0),
    _e("21_cdb_prefixado", "CDB Aurora 13% a.a. 2028",
       {**CDB, "emissor_segmento": "S1", "indexador": "prefixado", "taxa": 0.13, "vencimento_ano": 2028},
       "nao_recomenda", "R43_PRE_IPCA_VIA_TESOURO"),
    _e("22_cdi_mais_spread", "CDB Banco Aurora CDI + 2% vencimento 2029",
       {**CDB, "emissor_segmento": "S1", "indexador": "cdi", "taxa": 0.02, "percentual_cdi": None,
        "vencimento_ano": 2029},
       "recomenda", "R43_VARAL", objetivo="varal de vencimentos"),
    _e("23_liquidez_d30_na_reserva", "CDB Aurora 108% CDI liquidez D+30 para reserva de emergência",
       {**CDB, "emissor_segmento": "S1", "indexador": "cdi", "percentual_cdi": 1.08, "liquidez_dias": 30,
        "prazo_objetivo_anos": 0},
       "nao_recomenda", "R42_RESERVA_SO_PRODUTOS_ACEITOS"),
]


def _conferir(r, e):
    assert r["veredito"] == e["veredito"]
    if e["regra"]:
        assert e["regra"] in {x["regra_id"] for x in r["regras_disparadas"]}
    if e["objetivo"]:
        assert e["objetivo"] in (r["objetivo"] or "")


def test_sao_23_entradas_distintas():
    assert len(INEDITAS) == len({e["texto"] for e in INEDITAS}) == 23


@pytest.mark.parametrize("e", [
    pytest.param(e, id=e["id"]) for e in INEDITAS if e["veredito"]])
def test_gabarito_coerente_com_o_motor(e, regras, parametros):
    _conferir(avaliar(e["car"], regras, parametros, HOJE.year), e)


class BaseSimulada:
    """Mesmos métodos de src.data.ativos.BaseDatabricks, com as linhas deste arquivo."""

    def __init__(self, regras, parametros, extra=()):
        self._regras, self._parametros = regras, parametros
        self.extra = dict(extra)

    def emissores(self): return EMISSORES + self.extra.get("emissores", [])
    def titulos_tesouro(self): return TESOURO + self.extra.get("tesouro", [])
    def fiis(self): return FIIS + self.extra.get("fiis", [])
    def fundos(self): return FUNDOS + self.extra.get("fundos", [])
    def fundo(self, fundo_id): return next((f for f in self.fundos() if f["fundo_id"] == fundo_id), None)
    def termos_busca(self): return EXPANSOES
    def regras(self): return self._regras
    def parametros(self): return self._parametros


@pytest.fixture
def base(linhas_regras, linhas_parametros):
    return BaseSimulada(linhas_regras, linhas_parametros)


@pytest.mark.parametrize("e", [pytest.param(e, id=e["id"]) for e in INEDITAS])
def test_texto_ate_o_veredito(e, base):
    r = analisar(e["texto"], base, HOJE)
    assert r["status"] == e["status"]
    if e["status"] != "identificado":
        assert r["avaliacao"] is None
    if e["escolha"] is not None:
        r = analisar(e["texto"], base, HOJE, escolha=r["candidatos"][e["escolha"]]["escolha"])
    lidas = {c: r["caracteristicas"].get(c) for c in e["car"]}
    assert lidas == e["car"]
    if e["veredito"]:
        _conferir(r["avaliacao"], e)


# ------------------------------------------------------------------ exemplos do enunciado (números simulados)

def _titulo(tipo_titulo, tipo, indexador, venc):
    return {"tipo_titulo": tipo_titulo, "vencimento": venc, "vencimento_ano": venc.year, "tipo": tipo, "classe": "tesouro",
            "emissor": "Tesouro Nacional", "emissor_segmento": "governo", "isento_ir": False, "indexador": indexador}


ENUNCIADO = {
    "emissores": [
        {"cnpj_raiz": "90000010", "nome": "ITAU SIMULADO", "nome_busca": "ITAU SIMULADO", "aliases": "BANCO ITAU|ITAU",
         "emissor_segmento": "S1"},
        {"cnpj_raiz": "90000011", "nome": "INTER SIMULADO", "nome_busca": "INTER SIMULADO", "aliases": "BANCO INTER|INTER",
         "emissor_segmento": "S3"},
    ],
    "tesouro": [_titulo("Tesouro IPCA+", "tesouro_ipca", "ipca", date(2035, 5, 15)),
                _titulo("Tesouro IPCA+ com Juros Semestrais", "tesouro_ipca_juros_semestrais", "ipca", date(2035, 5, 15)),
                _titulo("Tesouro IPCA+", "tesouro_ipca", "ipca", date(2045, 5, 15))],
    "fiis": [{"ticker": "HGLG11", "cnpj": "90000012000100", "nome": "FII LOGISTICO", "nome_busca": "FII LOGISTICO",
              "classe": "fii", "tipo_fii": "tijolo", "n_imoveis": 20, "n_inquilinos": 50, "n_regioes": 5, "cotistas": 1}],
    "fundos": [{"fundo_id": str(n), "cnpj": f"{n:014d}", "nome": nome, "nome_busca": nome, "classe": "fundo",
                "classe_fundo": "renda_fixa", "eh_fic": False, "liquidez_dias": 31, "historico_anos": anos,
                "rentab_vs_cdi_12m": pct, "emissor_segmento": "S2", "publico_alvo": "geral", "cotistas": 100 - n}
               for n, nome, anos, pct in [(1, "XP RENDA FIXA CREDITO PRIVADO", 9.0, 1.07),
                                          (2, "XP PLUS CREDITO PRIVADO LONGO PRAZO", 9.0, 0.97)]],
}


@pytest.mark.parametrize("texto, escolha, veredito, objetivo, regra, encontrado", [
    # seção 2.1
    ("CDB Banco Inter 110% CDI liquidez diária", None, "nao_recomenda", None, "R43_FGC_NAO_E_CARTA_BRANCA", True),
    ("Tesouro IPCA+ 2035", None, "recomenda", "varal de vencimentos", "R43_IPCA_LONGO_PRAZO", True),
    ("PETR4", None, "recomenda_com_condicao", "aposentadoria", "R46_FILTROS_ACAO", False),
    ("fundo XP Crédito Privado", 0, "recomenda_com_condicao", "varal de vencimentos", "R44_FUNDO_RF_ACIMA_DO_PISO", True),
    ("fundo XP Crédito Privado", 1, "nao_recomenda", None, "R44_PISO_CDI", True),
    # seção 5 (o FII também é da 2.1)
    ("CDB Banco Itaú 100% CDI liquidez diária", None, "recomenda_com_condicao", "reserva de emergência",
     "R42_RESERVA_CDB", True),
    ("CDB Banco Pequeno S.A. 130% CDI vencimento 2028", None, "nao_recomenda", None, "R43_FGC_EMISSOR_SEM_DADOS", False),
    ("HGLG11", None, "recomenda", "aposentadoria (renda passiva)", "R45_MULTI_MULTI_MULTI", True),
    ("Tesouro IPCA+ 2045", None, "nao_recomenda", None, "R43_VENCIMENTO_MAXIMO", True),
])
def test_exemplos_do_enunciado(texto, escolha, veredito, objetivo, regra, encontrado, linhas_regras, linhas_parametros):
    base = BaseSimulada(linhas_regras, linhas_parametros, ENUNCIADO)
    r = analisar(texto, base, HOJE)
    assert r["status"] == ("identificado" if escolha is None else "escolher")
    if escolha is not None:
        r = analisar(texto, base, HOJE, escolha=r["candidatos"][escolha]["escolha"])
    _conferir(r["avaliacao"], {"veredito": veredito, "objetivo": objetivo, "regra": regra})
    assert (r["mensagem"] is None) is encontrado
    if not encontrado:
        assert r["mensagem"].startswith("Não encontrei dados de")


# ------------------------------------------------------------------ o nome nunca decide

@pytest.mark.parametrize("segmento, veredito", [("S1", "recomenda"), ("S4", "nao_recomenda")])
def test_trocar_so_o_nome_nao_muda_o_veredito(segmento, veredito, linhas_regras, linhas_parametros):
    saidas = []
    for i, nome in enumerate(["TUPI", "ITAU", "ZEBRA", "PEQUENO"]):
        base = BaseSimulada(linhas_regras, linhas_parametros, {"emissores": [
            {"cnpj_raiz": str(i), "nome": nome, "nome_busca": nome, "aliases": None, "emissor_segmento": segmento}]})
        a = analisar(f"CDB Banco {nome} 110% CDI 2029", base, HOJE)["avaliacao"]
        saidas.append((a["veredito"], a["objetivo"], [x["regra_id"] for x in a["regras_disparadas"]]))
    assert saidas[0][0] == veredito and all(s == saidas[0] for s in saidas)


def test_trocar_so_o_ticker_nao_muda_o_veredito(linhas_regras, linhas_parametros):
    saidas = []
    for ticker in ("HGLG11", "AAAA11", "ZZZZ11"):
        base = BaseSimulada(linhas_regras, linhas_parametros, {"fiis": [dict(FIIS[0], ticker=ticker)]})
        a = analisar(ticker, base, HOJE)["avaliacao"]
        saidas.append((a["veredito"], a["objetivo"], [x["regra_id"] for x in a["regras_disparadas"]]))
    assert all(s == saidas[0] for s in saidas)


def test_update_em_parametro_muda_o_veredito_pelo_texto(linhas_regras, linhas_parametros):
    trocados = [dict(p, valor='["S1", "S3"]') if p["chave"] == "segmentos_banco_grande" else p for p in linhas_parametros]
    texto = "CDB Cerrado 110% CDI 2029"
    assert analisar(texto, BaseSimulada(linhas_regras, linhas_parametros), HOJE)["avaliacao"]["veredito"] == "nao_recomenda"
    assert analisar(texto, BaseSimulada(linhas_regras, trocados), HOJE)["avaliacao"]["veredito"] == "recomenda"


@pytest.mark.parametrize("texto, regra", [("fundo de ações", "R44_FUNDO_ACOES"), ("fundo cambial", "R41_FUNDO_CAMBIAL")])
def test_fundo_so_com_a_classe_no_texto_tem_veredito(texto, regra, base):
    r = analisar(texto, base, HOJE)
    assert r["mensagem"].endswith("pelas características informadas, a regra diz:")
    _conferir(r["avaliacao"], {"veredito": "recomenda_com_condicao", "regra": regra, "objetivo": None})
    assert r["avaliacao"]["objetivo"]
