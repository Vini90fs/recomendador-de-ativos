"""Correções da auditoria de 12/12/2026 (decisoes.md D28 a D34): um bloco por correção.

Só características, nenhum nome de ativo. Entradas e saídas esperadas, sem lógica de decisão.
"""
import itertools

import pytest

from src.engine import avaliar, parametros_de_linhas
from tests.conftest import ANO_REFERENCIA

CDB_S1 = {"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S1", "indexador": "cdi",
          "percentual_cdi": 1.0, "isento_ir": False}
LCI_S1 = {**CDB_S1, "tipo": "lci", "isento_ir": True, "percentual_cdi": 0.92}
TESOURO_IPCA = {"classe": "tesouro", "tipo": "tesouro_ipca", "indexador": "ipca", "emissor_segmento": "governo",
                "isento_ir": False}
FII_MULTI = {"classe": "fii", "tipo_fii": "tijolo", "n_imoveis": 21, "n_inquilinos": 51, "n_regioes": 5,
             "isento_ir": True}
FUNDO_ACOES = {"classe": "fundo", "classe_fundo": "acoes", "historico_anos": 9, "liquidez_dias": 30}


def _avaliar(car, regras, parametros):
    r = avaliar(car, regras, parametros, ANO_REFERENCIA)
    return r, {x["regra_id"]: x for x in r["regras_disparadas"]}


def _com_update(linhas, chave, valor):
    """O equivalente a um UPDATE em gold.parametros."""
    assert chave in {p["chave"] for p in linhas}
    return parametros_de_linhas([dict(p, valor=valor) if p["chave"] == chave else p for p in linhas])


# --- os 4 exemplos da seção 5 do enunciado, descritos por características ---------------------------

@pytest.mark.parametrize("car, veredito, objetivo, regra", [
    pytest.param({**CDB_S1, "liquidez_dias": 0}, "recomenda_com_condicao", "reserva de emergência",
                 "R42_RESERVA_CDB", id="cdb_banco_grande_liquidez_diaria"),
    pytest.param({**CDB_S1, "emissor_segmento": "S4", "percentual_cdi": 1.30, "vencimento_ano": 2028},
                 "nao_recomenda", None, "R43_FGC_NAO_E_CARTA_BRANCA", id="cdb_banco_pequeno_130_cdi"),
    pytest.param(FII_MULTI, "recomenda", "aposentadoria (renda passiva)", "R45_MULTI_MULTI_MULTI",
                 id="fii_tijolo_logistico_isento"),
    pytest.param({**TESOURO_IPCA, "vencimento_ano": 2045}, "nao_recomenda", None, "R43_VENCIMENTO_MAXIMO",
                 id="tesouro_ipca_2045"),
])
def test_exemplos_da_secao_5(car, veredito, objetivo, regra, regras, parametros):
    r, ids = _avaliar(car, regras, parametros)
    assert r["veredito"] == veredito
    assert r["objetivo"] == objetivo
    assert regra in ids


# --- a. regras de isento só para renda fixa direta ---------------------------------------------------

@pytest.mark.parametrize("car", [
    FII_MULTI,
    {**FII_MULTI, "percentual_cdi": 1.0},
    {"classe": "fii", "tipo_fii": "papel", "isento_ir": True},
    {"classe": "fundo", "classe_fundo": "renda_fixa", "isento_ir": True, "percentual_cdi": 1.0},
])
def test_a_regras_de_isento_nao_valem_fora_da_renda_fixa_direta(car, regras, parametros):
    _, ids = _avaliar(car, regras, parametros)
    assert not {"R43_ISENTO_SEM_TAXA", "R43_ISENTO_EQUIVALENTE_BRUTO"} & set(ids)


def test_a_regras_de_isento_continuam_valendo_para_lci(regras, parametros):
    assert "R43_ISENTO_EQUIVALENTE_BRUTO" in _avaliar({**LCI_S1, "vencimento_ano": 2029}, regras, parametros)[1]
    assert "R43_ISENTO_SEM_TAXA" in _avaliar({**LCI_S1, "percentual_cdi": None}, regras, parametros)[1]


# --- b. título já vencido ----------------------------------------------------------------------------

@pytest.mark.parametrize("car", [TESOURO_IPCA, CDB_S1, LCI_S1])
def test_b_titulo_vencido_nao_e_recomendado(car, regras, parametros):
    r, ids = _avaliar({**car, "vencimento_ano": 2024}, regras, parametros)
    assert r["veredito"] == "nao_recomenda"
    assert "R43_TITULO_VENCIDO" in ids and "R43_ANTES_DO_VARAL" not in ids
    assert r["alternativa"]


def test_b_titulo_que_vence_no_ano_corrente_nao_conta_como_vencido(regras, parametros):
    r, ids = _avaliar({**TESOURO_IPCA, "vencimento_ano": ANO_REFERENCIA}, regras, parametros)
    assert "R43_TITULO_VENCIDO" not in ids
    assert r["veredito"] == "recomenda_com_condicao" and r["objetivo"] == "objetivos com data"


# --- c. vencimento depois do prazo do objetivo -------------------------------------------------------

@pytest.mark.parametrize("vencimento, prazo, dispara", [
    (2035, 3, True), (2030, 3, True), (2029, 3, False), (2028, 3, False), (2035, None, False), (None, 3, False),
])
def test_c_vencimento_depois_do_objetivo(vencimento, prazo, dispara, regras, parametros):
    r, ids = _avaliar({**TESOURO_IPCA, "vencimento_ano": vencimento, "prazo_objetivo_anos": prazo},
                      regras, parametros)
    assert ("R43_VENCE_DEPOIS_DO_OBJETIVO" in ids) is dispara
    assert (r["veredito"] == "nao_recomenda") is dispara


def test_c_mensagem_e_alternativa_usam_o_prazo_pedido(regras, parametros):
    r, ids = _avaliar({**TESOURO_IPCA, "vencimento_ano": 2035, "prazo_objetivo_anos": 3}, regras, parametros)
    assert "6 ano(s) depois do objetivo" in ids["R43_VENCE_DEPOIS_DO_OBJETIVO"]["mensagem"]
    assert "3 ano(s)" in r["alternativa"]


def test_c_cdb_de_liquidez_diaria_e_isento_pelo_parametro_da_reserva(regras, linhas_parametros):
    cdb = {**CDB_S1, "vencimento_ano": 2030, "prazo_objetivo_anos": 1}
    parametros = parametros_de_linhas(linhas_parametros)
    assert "R43_VENCE_DEPOIS_DO_OBJETIVO" not in _avaliar({**cdb, "liquidez_dias": 0}, regras, parametros)[1]
    assert "R43_VENCE_DEPOIS_DO_OBJETIVO" in _avaliar({**cdb, "liquidez_dias": 1}, regras, parametros)[1]
    assert "R43_VENCE_DEPOIS_DO_OBJETIVO" in _avaliar(cdb, regras, parametros)[1]
    # A isenção vem do parâmetro: com D+1 aceito na reserva, o mesmo CDB passa a ser isento.
    com_d1 = _com_update(linhas_parametros, "liquidez_max_reserva_dias", "1")
    assert "R43_VENCE_DEPOIS_DO_OBJETIVO" not in _avaliar({**cdb, "liquidez_dias": 1}, regras, com_d1)[1]


@pytest.mark.parametrize("tipo", ["cdb", "lci", "lca", None])
def test_c_isencao_de_liquidez_diaria_vale_para_toda_a_renda_fixa_bancaria(tipo, regras, parametros):
    titulo = {**LCI_S1, "tipo": tipo, "vencimento_ano": 2030, "prazo_objetivo_anos": 1}
    r, ids = _avaliar({**titulo, "liquidez_dias": 0}, regras, parametros)
    assert "R43_VENCE_DEPOIS_DO_OBJETIVO" not in ids and r["veredito"] != "nao_recomenda"
    assert "R43_VENCE_DEPOIS_DO_OBJETIVO" in _avaliar({**titulo, "liquidez_dias": 90}, regras, parametros)[1]


def test_c_isencao_nao_vale_para_outras_classes(regras, parametros):
    _, ids = _avaliar({**TESOURO_IPCA, "vencimento_ano": 2030, "prazo_objetivo_anos": 1, "liquidez_dias": 0},
                      regras, parametros)
    assert "R43_VENCE_DEPOIS_DO_OBJETIVO" in ids


def test_c_reserva_continua_na_regra_propria(regras, parametros):
    _, ids = _avaliar({**TESOURO_IPCA, "vencimento_ano": 2030, "prazo_objetivo_anos": 0}, regras, parametros)
    assert "R42_RESERVA_SO_PRODUTOS_ACEITOS" in ids and "R43_VENCE_DEPOIS_DO_OBJETIVO" not in ids


# --- d. FII sem tipo ou híbrido, fundo sem classe ----------------------------------------------------

@pytest.mark.parametrize("car, regra", [
    ({"classe": "fii"}, "R45_TIPO_NAO_DEFINIDO"),
    ({"classe": "fii", "tipo_fii": "hibrido"}, "R45_TIPO_NAO_DEFINIDO"),
    ({"classe": "fundo"}, "R44_FUNDO_SEM_CLASSE"),
])
def test_d_dado_de_caracterizacao_ausente_vira_condicao(car, regra, regras, parametros):
    r, ids = _avaliar(car, regras, parametros)
    assert r["veredito"] == "recomenda_com_condicao"
    assert r["objetivo"]
    assert ids[regra]["mensagem"].startswith("Não encontrei dados de")


def test_d_fii_sem_tipo_de_inquilino_unico_segue_reprovado(regras, parametros):
    assert _avaliar({"classe": "fii", "n_inquilinos": 1}, regras, parametros)[0]["veredito"] == "nao_recomenda"


# --- e. fundo de ações nos bloqueios de renda variável -----------------------------------------------

@pytest.mark.parametrize("extra, regra", [
    ({"prazo_objetivo_anos": 3}, "R41_RV_PRAZO_CURTO"),
    ({"perfil_investidor": "iniciante"}, "R41_INICIANTE_SO_RF"),
])
def test_e_fundo_de_acoes_entra_nos_bloqueios_de_renda_variavel(extra, regra, regras, parametros):
    r, ids = _avaliar({**FUNDO_ACOES, **extra}, regras, parametros)
    assert r["veredito"] == "nao_recomenda" and regra in ids


@pytest.mark.parametrize("extra", [{"prazo_objetivo_anos": 3}, {"perfil_investidor": "iniciante"}])
def test_e_fundo_de_renda_fixa_nao_e_renda_variavel(extra, regras, parametros):
    _, ids = _avaliar({**FUNDO_ACOES, "classe_fundo": "renda_fixa", **extra}, regras, parametros)
    assert not {"R41_RV_PRAZO_CURTO", "R41_INICIANTE_SO_RF"} & set(ids)


# --- f. toda recomendação tem objetivo ---------------------------------------------------------------

_PRAZOS = [None, 0, 1, 4, 10]
VARREDURAS = {
    "renda_fixa": {
        "classe": ["renda_fixa_bancaria", "tesouro", "credito_privado"], "tipo": ["cdb", "lci", None],
        "emissor_segmento": ["S1", "S4", "gigante", "governo", None], "indexador": ["cdi", "ipca", None],
        "percentual_cdi": [None, 0.8, 1.1], "vencimento_ano": [None, 2024, 2026, 2027, 2030, 2045],
        "liquidez_dias": [None, 0, 30], "isento_ir": [None, True], "prazo_objetivo_anos": _PRAZOS},
    "fundo": {
        "classe": ["fundo"], "classe_fundo": ["di", "renda_fixa", "acoes", "cambial", "multimercado", None],
        "emissor_segmento": ["S1", None], "rentab_vs_cdi_12m": [None, 0.9, 1.1], "historico_anos": [None, 2, 9],
        "liquidez_dias": [None, 0, 3, 30], "eh_fic": [None, True], "publico_alvo": [None, "qualificado"],
        "prazo_objetivo_anos": _PRAZOS},
    "renda_variavel": {
        "classe": ["fii", "acao"],
        "tipo_fii": [None, "tijolo", "papel", "hibrido", "infraestrutura", "agro", "desenvolvimento",
                     "fundo_de_fundos"],
        "n_imoveis": [None, 1, 9], "n_inquilinos": [None, 1, 9], "n_regioes": [None, 1, 9],
        "isento_ir": [None, True], "prazo_objetivo_anos": _PRAZOS},
}


@pytest.mark.parametrize("nome", VARREDURAS)
def test_f_toda_recomendacao_tem_objetivo(nome, regras, parametros):
    campos = VARREDURAS[nome]
    sem_objetivo = []
    for valores in itertools.product(*campos.values()):
        car = dict(zip(campos, valores))
        r = avaliar(car, regras, parametros, ANO_REFERENCIA)
        if r["veredito"] in ("recomenda", "recomenda_com_condicao") and not r["objetivo"]:
            sem_objetivo.append(car)
    assert len(sem_objetivo) == 0, sem_objetivo[:3]


def test_f_isento_de_liquidez_diaria_sem_vencimento_tem_objetivo_e_condicao(regras, parametros):
    r, ids = _avaliar({**LCI_S1, "liquidez_dias": 0}, regras, parametros)
    assert r["veredito"] == "recomenda_com_condicao" and r["objetivo"] == "objetivos com data"
    assert "R43_LIQUIDEZ_DIARIA_SEM_VENCIMENTO" in ids


# --- g. piso de CDB, LCI e LCA pós-fixados -----------------------------------------------------------

PISOS = {"R43_PISO_CDI_BANCARIA", "R43_PISO_CDI_BANCARIA_ISENTO"}


@pytest.mark.parametrize("car, percentual, esperada", [
    (CDB_S1, 0.89, {"R43_PISO_CDI_BANCARIA"}),
    (CDB_S1, 0.90, set()),
    (CDB_S1, 1.00, set()),
    ({**CDB_S1, "isento_ir": None}, 0.70, {"R43_PISO_CDI_BANCARIA"}),
    # Isento pelo equivalente bruto (IR de 15%): 80% equivale a 94,1%; 76,5%, a 90%; 76%, a 89,4%.
    (LCI_S1, 0.80, set()),
    (LCI_S1, 0.765, set()),
    (LCI_S1, 0.76, {"R43_PISO_CDI_BANCARIA_ISENTO"}),
])
def test_g_piso_da_renda_fixa_bancaria(car, percentual, esperada, regras, parametros):
    r, ids = _avaliar({**car, "percentual_cdi": percentual, "vencimento_ano": 2029}, regras, parametros)
    assert PISOS & set(ids) == esperada
    assert r["veredito"] == ("recomenda_com_condicao" if esperada else "recomenda")
    assert r["objetivo"] == "varal de vencimentos"


def test_g_piso_e_parametro(regras, linhas_parametros):
    cdb = {**CDB_S1, "percentual_cdi": 0.95, "vencimento_ano": 2029}
    assert _avaliar(cdb, regras, parametros_de_linhas(linhas_parametros))[0]["veredito"] == "recomenda"
    depois = _com_update(linhas_parametros, "piso_cdi_rf_bancaria", "1.0")
    assert _avaliar(cdb, regras, depois)[0]["veredito"] == "recomenda_com_condicao"


# --- FII que investe em outros FIIs (4.4 por analogia) -----------------------------------------------

def test_fundo_de_fiis_fica_de_fora(regras, parametros):
    r, ids = _avaliar({"classe": "fii", "tipo_fii": "fundo_de_fundos", "isento_ir": True}, regras, parametros)
    assert r["veredito"] == "nao_recomenda" and r["alternativa"]
    assert ids["R44_FII_FUNDO_DE_FUNDOS"]["secao"] == "4.4"
    assert "analogia" in ids["R44_FII_FUNDO_DE_FUNDOS"]["nome"]


def test_fundo_de_fiis_e_parametro(regras, linhas_parametros):
    _, ids = _avaliar({"classe": "fii", "tipo_fii": "fundo_de_fundos"}, regras,
                      _com_update(linhas_parametros, "tipos_fii_fundo_de_fundos", "[]"))
    assert "R44_FII_FUNDO_DE_FUNDOS" not in ids


# --- Fase 5: vencido (data completa) e Tesouro fora da base ------------------------------------------

@pytest.mark.parametrize("vencido, veredito", [(True, "nao_recomenda"), (False, "recomenda_com_condicao"),
                                               (None, "recomenda_com_condicao")])
def test_vencido_no_proprio_ano(vencido, veredito, regras, parametros):
    r, ids = _avaliar({**CDB_S1, "vencimento_ano": ANO_REFERENCIA, "vencido": vencido}, regras, parametros)
    assert r["veredito"] == veredito
    assert ("R43_TITULO_VENCIDO" in ids) is (vencido is True)


def test_vencido_ilegivel_e_ignorado(regras, parametros):
    r, ids = _avaliar({**CDB_S1, "vencimento_ano": ANO_REFERENCIA, "vencido": "talvez"}, regras, parametros)
    assert "R43_TITULO_VENCIDO" not in ids and r["campos_ignorados"] == ["vencido"]


@pytest.mark.parametrize("fonte, veredito", [("texto", "recomenda_com_condicao"), ("base", "recomenda")])
def test_tesouro_fora_da_base_recebe_condicao(fonte, veredito, regras, parametros):
    r, ids = _avaliar({**TESOURO_IPCA, "vencimento_ano": 2035, "fonte_dados": fonte}, regras, parametros)
    assert r["veredito"] == veredito and r["objetivo"]
    assert ("R43_TESOURO_FORA_DA_BASE" in ids) is (fonte == "texto")


def test_tesouro_fora_da_base_nao_afrouxa_o_vencimento_maximo(regras, parametros):
    r, _ = _avaliar({**TESOURO_IPCA, "vencimento_ano": 2045, "fonte_dados": "texto"}, regras, parametros)
    assert r["veredito"] == "nao_recomenda"


def test_isento_com_taxa_em_outro_indexador_nao_diz_que_faltou_a_taxa(regras, parametros):
    r = avaliar({**LCI_S1, "percentual_cdi": None, "indexador": "ipca", "taxa": 0.06}, regras, parametros, 2026)
    texto = next(x["mensagem"] for x in r["regras_disparadas"] if x["regra_id"] == "R43_ISENTO_SEM_TAXA")
    assert "percentual do CDI" in texto and "dados da taxa" not in texto
    assert r["veredito"] == "nao_recomenda"  # D3: a mensagem mudou, o veredito não
