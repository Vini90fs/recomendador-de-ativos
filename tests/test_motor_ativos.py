"""Ativos que não aparecem nos exemplos do enunciado, descritos só por características.

Cada caso é entrada -> saída esperada. Nenhum caso tem nome de ativo ou de emissor:
o motor tem de acertar pelo tipo. As regras e parâmetros são os seeds reais.
"""
import pytest

from src.engine import avaliar
from tests.conftest import ANO_REFERENCIA

CASOS = [
    pytest.param(
        {"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S1", "indexador": "cdi",
         "percentual_cdi": 1.02, "liquidez_dias": 0, "isento_ir": False},
        "recomenda_com_condicao", "reserva de emergência",
        {"R42_RESERVA_CDB", "R43_FGC_BANCO_GRANDE"},
        id="cdb_s1_liquidez_diaria"),
    pytest.param(
        {"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S4", "indexador": "cdi",
         "percentual_cdi": 1.25, "vencimento_ano": 2029, "isento_ir": False},
        "nao_recomenda", None,
        {"R43_FGC_NAO_E_CARTA_BRANCA", "R43_VARAL"},
        id="cdb_s4_125_cdi"),
    pytest.param(
        {"classe": "renda_fixa_bancaria", "tipo": "lci", "emissor_segmento": "S1", "indexador": "cdi",
         "percentual_cdi": 0.92, "vencimento_ano": 2029, "isento_ir": True},
        "recomenda", "varal de vencimentos",
        {"R43_FGC_BANCO_GRANDE", "R43_VARAL", "R43_ISENTO_EQUIVALENTE_BRUTO"},
        id="lci_s1_isenta"),
    pytest.param(
        {"classe": "tesouro", "tipo": "tesouro_ipca", "indexador": "ipca", "taxa": 0.068,
         "vencimento_ano": 2041, "emissor_segmento": "governo"},
        "nao_recomenda", None,
        {"R43_VENCIMENTO_MAXIMO"},
        id="tesouro_ipca_2041"),
    pytest.param(
        {"classe": "tesouro", "tipo": "tesouro_prefixado", "indexador": "prefixado", "taxa": 0.135,
         "vencimento_ano": 2029, "emissor_segmento": "governo"},
        "recomenda", "varal de vencimentos",
        {"R43_VARAL"},
        id="tesouro_prefixado_2029"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "multimercado", "historico_anos": 10, "liquidez_dias": 30,
         "rentab_vs_cdi_12m": 1.10, "emissor_segmento": "S1"},
        "nao_recomenda", None,
        {"R44_FUNDOS_EXCLUIDOS"},
        id="fundo_multimercado"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "renda_fixa", "historico_anos": 8, "liquidez_dias": 1,
         "rentab_vs_cdi_12m": 0.98, "emissor_segmento": "S1"},
        "nao_recomenda", None,
        {"R44_PISO_CDI", "R44_ESCADA_LIQUIDEZ_CURTA"},
        id="fundo_rf_98_cdi"),
    pytest.param(
        {"classe": "fii", "tipo_fii": "tijolo", "setor": "corporativo", "n_imoveis": 1, "n_inquilinos": 1,
         "n_regioes": 1},
        "nao_recomenda", None,
        {"R45_INQUILINO_UNICO", "R45_TIJOLO_SEM_DIVERSIFICACAO"},
        id="fii_inquilino_unico"),
    pytest.param(
        {"classe": "fii", "tipo_fii": "desenvolvimento", "n_imoveis": 3, "n_regioes": 2},
        "nao_recomenda", None,
        {"R45_TIPOS_EXCLUIDOS"},
        id="fii_desenvolvimento"),
    pytest.param(
        {"classe": "fii", "tipo_fii": "tijolo", "setor": "logistico", "n_imoveis": 12, "n_inquilinos": 40,
         "n_regioes": 6},
        "recomenda", "aposentadoria (renda passiva)",
        {"R45_MULTI_MULTI_MULTI"},
        id="fii_tijolo_multi_multi_multi"),
    pytest.param(
        {"classe": "acao", "setor": "energia eletrica", "prazo_objetivo_anos": 3},
        "nao_recomenda", None,
        {"R41_RV_PRAZO_CURTO", "R46_FILTROS_ACAO"},
        id="acao_objetivo_3_anos"),
    pytest.param(
        {"classe": "criptoativo", "tipo": "moeda digital"},
        "sem_regra_aplicavel", None,
        set(),
        id="ativo_sem_regra_aplicavel"),
    # Casos extras, também fora dos exemplos do enunciado.
    pytest.param(
        {"classe": "fundo", "classe_fundo": "di", "liquidez_dias": 0, "emissor_segmento": "S1", "gestor_segmento": "S1",
         "rentab_vs_cdi_12m": 0.97, "historico_anos": 12},
        "recomenda_com_condicao", "reserva de emergência",
        {"R42_RESERVA_FUNDO_DI", "R44_ESCADA_LIQUIDEZ_CURTA"},
        id="fundo_di_d0_s1_abaixo_do_cdi_vale_para_reserva"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "di", "liquidez_dias": 0, "emissor_segmento": "S3", "gestor_segmento": "S3",
         "rentab_vs_cdi_12m": 0.97, "historico_anos": 12},
        "recomenda_com_condicao", "reserva de emergência",
        {"R42_RESERVA_FUNDO_DI", "R44_ESCADA_LIQUIDEZ_CURTA"},
        id="fundo_di_d0_s3_abaixo_do_cdi_vale_para_reserva"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "di", "liquidez_dias": 0, "emissor_segmento": "S4",
         "rentab_vs_cdi_12m": 0.97, "historico_anos": 12},
        "nao_recomenda", None,
        {"R44_PISO_CDI", "R44_ESCADA_LIQUIDEZ_CURTA"},
        id="fundo_di_d0_s4_abaixo_do_cdi"),
    pytest.param(
        {"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S1", "indexador": "prefixado",
         "taxa": 0.13, "vencimento_ano": 2030},
        "nao_recomenda", None,
        {"R43_PRE_IPCA_VIA_TESOURO", "R43_FGC_BANCO_GRANDE", "R43_VARAL"},
        id="cdb_prefixado_s1"),
    pytest.param(
        {"classe": "renda_fixa_bancaria", "tipo": "poupanca", "emissor_segmento": "S1", "liquidez_dias": 0},
        "nao_recomenda", None,
        {"R42_PROIBIDOS", "R43_FGC_BANCO_GRANDE", "R43_INDEXADOR_AUSENTE"},
        id="poupanca"),
    pytest.param(
        {"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": None, "indexador": "cdi",
         "percentual_cdi": 1.15, "vencimento_ano": 2028},
        "nao_recomenda", None,
        {"R43_FGC_EMISSOR_SEM_DADOS", "R43_VARAL"},
        id="cdb_emissor_fora_da_base"),
    pytest.param(
        {"classe": "credito_privado", "tipo": "debenture", "indexador": "cdi", "vencimento_ano": 2030},
        "nao_recomenda", None,
        {"R43_CREDITO_PRIVADO_SEM_DADOS", "R43_VARAL"},
        id="debenture_emissor_fora_da_base"),
    pytest.param(
        {"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S1", "vencimento_ano": 2029},
        "recomenda_com_condicao", "varal de vencimentos",
        {"R43_INDEXADOR_AUSENTE", "R43_FGC_BANCO_GRANDE", "R43_VARAL"},
        id="cdb_s1_sem_indexador"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "renda_fixa", "liquidez_dias": 30, "emissor_segmento": "S1"},
        "recomenda_com_condicao", "varal de vencimentos",
        {"R44_FUNDO_SEM_DADOS", "R44_ESCADA_LIQUIDEZ_LONGA"},
        id="fundo_rf_sem_rentabilidade_nem_historico"),
    pytest.param(
        {"classe": "tesouro", "tipo": "tesouro_selic", "indexador": "selic", "vencimento_ano": 2027},
        "recomenda_com_condicao", "objetivos com data",
        {"R43_ANTES_DO_VARAL"},
        id="tesouro_selic_vence_em_1_ano"),
    pytest.param(
        {"classe": "credito_privado", "tipo": "debenture", "emissor_segmento": "media", "indexador": "ipca",
         "vencimento_ano": 2031},
        "nao_recomenda", None,
        {"R43_CREDITO_PRIVADO_GIGANTE", "R43_VARAL"},
        id="debenture_empresa_media"),
    pytest.param(
        {"classe": "credito_privado", "tipo": "debenture", "emissor_segmento": "gigante", "indexador": "ipca",
         "vencimento_ano": 2031},
        "recomenda", "varal de vencimentos",
        {"R43_VARAL"},
        id="debenture_empresa_gigante"),
    pytest.param(
        {"classe": "estruturado", "tipo": "coe"},
        "nao_recomenda", None,
        {"R44_FUNDOS_EXCLUIDOS"},
        id="coe"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "renda_fixa", "historico_anos": 2, "liquidez_dias": 30,
         "rentab_vs_cdi_12m": 1.08},
        "nao_recomenda", None,
        {"R44_HISTORICO_LONGO", "R44_ESCADA_LIQUIDEZ_LONGA"},
        id="fundo_rf_historico_curto"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "renda_fixa", "historico_anos": 9, "liquidez_dias": 30,
         "rentab_vs_cdi_12m": 1.06, "prazo_objetivo_anos": 0},
        "nao_recomenda", None,
        {"R42_RESERVA_SO_PRODUTOS_ACEITOS", "R44_ESCADA_RESERVA", "R44_FUNDO_RF_ACIMA_DO_PISO",
         "R44_ESCADA_LIQUIDEZ_LONGA"},
        id="fundo_rf_d30_pedido_para_reserva"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "renda_fixa", "historico_anos": 9, "liquidez_dias": 30,
         "rentab_vs_cdi_12m": 1.06, "prazo_objetivo_anos": 4},
        "recomenda_com_condicao", "varal de vencimentos",
        {"R44_FUNDO_RF_ACIMA_DO_PISO", "R44_PREFERE_RF_DIRETA", "R44_ESCADA_LIQUIDEZ_LONGA"},
        id="fundo_rf_acima_do_cdi_objetivo_4_anos"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "renda_fixa", "historico_anos": 9, "liquidez_dias": 2,
         "rentab_vs_cdi_12m": 1.06, "prazo_objetivo_anos": 4},
        "recomenda_com_condicao", "varal de vencimentos",
        {"R44_FUNDO_RF_ACIMA_DO_PISO", "R44_PREFERE_RF_DIRETA", "R44_ESCADA_LIQUIDEZ_CURTA"},
        id="fundo_rf_liquidez_curta_objetivo_4_anos_prazo_manda"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "renda_fixa", "historico_anos": 9, "liquidez_dias": 3,
         "rentab_vs_cdi_12m": 1.04},
        "recomenda_com_condicao", "objetivos com data",
        {"R44_FUNDO_RF_ACIMA_DO_PISO", "R44_ESCADA_LIQUIDEZ_CURTA"},
        id="fundo_rf_d3_sem_prazo_informado"),
    pytest.param(
        {"classe": "fundo", "classe_fundo": "renda_fixa", "historico_anos": 9, "liquidez_dias": 30,
         "rentab_vs_cdi_12m": 1.04},
        "recomenda_com_condicao", "varal de vencimentos",
        {"R44_FUNDO_RF_ACIMA_DO_PISO", "R44_ESCADA_LIQUIDEZ_LONGA"},
        id="fundo_rf_d30_sem_prazo_informado"),
    pytest.param(
        {"classe": "fii", "tipo_fii": "papel"},
        "recomenda_com_condicao", "aposentadoria (renda passiva)",
        {"R45_MINIMO_TIJOLO"},
        id="fii_papel"),
    pytest.param(
        {"classe": "fii", "tipo_fii": "tijolo", "n_imoveis": 8},
        "recomenda_com_condicao", "aposentadoria (renda passiva)",
        {"R45_DIVERSIFICACAO_NAO_VERIFICADA"},
        id="fii_tijolo_sem_dados_de_inquilinos"),
    pytest.param(
        {"classe": "fii", "tipo_fii": "tijolo", "n_imoveis": 12, "n_inquilinos": 40, "n_regioes": 6,
         "perfil_investidor": "iniciante"},
        "nao_recomenda", None,
        {"R41_INICIANTE_SO_RF", "R45_MULTI_MULTI_MULTI"},
        id="fii_bom_para_iniciante"),
    pytest.param(
        {"classe": "acao", "setor": "saneamento", "prazo_objetivo_anos": 20},
        "recomenda_com_condicao", "aposentadoria (longo prazo)",
        {"R46_FILTROS_ACAO"},
        id="acao_objetivo_20_anos"),
]


@pytest.mark.parametrize("caracteristicas, veredito, objetivo, ids_disparados", CASOS)
def test_veredito_por_caracteristicas(caracteristicas, veredito, objetivo, ids_disparados, regras, parametros):
    r = avaliar(caracteristicas, regras, parametros, ANO_REFERENCIA)
    assert r["veredito"] == veredito
    assert r["objetivo"] == objetivo
    assert {x["regra_id"] for x in r["regras_disparadas"]} == ids_disparados


def test_toda_regra_disparada_cita_secao_e_nome(regras, parametros):
    r = avaliar({"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S4",
                 "indexador": "cdi", "percentual_cdi": 1.25, "vencimento_ano": 2029}, regras, parametros, ANO_REFERENCIA)
    assert [(x["secao"], x["nome"]) for x in r["regras_disparadas"]] == [
        ("4.3", "O FGC não é carta branca"),
        ("4.3", "Varal de vencimentos: começa no prazo mínimo, um vencimento por ano"),
    ]


def test_mensagem_do_fgc_so_usa_dados_do_ativo_e_parametros(regras, parametros):
    r = avaliar({"classe": "renda_fixa_bancaria", "tipo": "cdb", "emissor_segmento": "S4", "indexador": "cdi",
                 "percentual_cdi": 1.0, "vencimento_ano": 2029}, regras, parametros, ANO_REFERENCIA)
    mensagem = next(x["mensagem"] for x in r["regras_disparadas"] if x["regra_id"] == "R43_FGC_NAO_E_CARTA_BRANCA")
    assert mensagem == ("Emissor com segmento prudencial S4, fora dos segmentos de banco grande (S1, S2, S3). "
                        "O FGC não é carta branca: mesmo dentro do limite do FGC, só governo e bancos grandes.")


def test_nao_recomenda_traz_alternativa(regras, parametros):
    r = avaliar({"classe": "tesouro", "tipo": "tesouro_ipca", "indexador": "ipca", "vencimento_ano": 2041},
                regras, parametros, ANO_REFERENCIA)
    assert r["alternativa"] == "O mesmo tipo de título com vencimento anterior a 2040."


def test_lci_mostra_equivalente_bruto(regras, parametros):
    r = avaliar({"classe": "renda_fixa_bancaria", "tipo": "lci", "emissor_segmento": "S1", "indexador": "cdi",
                 "percentual_cdi": 0.92, "vencimento_ano": 2029, "isento_ir": True},
                regras, parametros, ANO_REFERENCIA)
    assert r["caracteristicas"]["aliquota_ir"] == 0.15
    assert r["caracteristicas"]["percentual_cdi_bruto_equiv"] == pytest.approx(1.082353, abs=1e-6)
    mensagem = next(x["mensagem"] for x in r["regras_disparadas"] if x["regra_id"] == "R43_ISENTO_EQUIVALENTE_BRUTO")
    assert mensagem == ("Isento de IR: 92,00% do CDI equivale a 108,24% do CDI num título tributado "
                        "(alíquota de 15,0%; alíquota suposta: não).")


def test_lci_sem_vencimento_usa_aliquota_suposta(regras, parametros):
    r = avaliar({"classe": "renda_fixa_bancaria", "tipo": "lci", "emissor_segmento": "S1", "indexador": "cdi",
                 "percentual_cdi": 0.90, "isento_ir": True},
                regras, parametros, ANO_REFERENCIA)
    assert r["caracteristicas"]["aliquota_ir_suposta"] is True
    assert r["caracteristicas"]["percentual_cdi_bruto_equiv"] == pytest.approx(1.058824, abs=1e-6)


def test_lca_isenta_curta_tem_equivalente_maior(regras, parametros):
    # 1 ano até o vencimento -> 365 dias -> faixa de 17,5%
    r = avaliar({"classe": "renda_fixa_bancaria", "tipo": "lca", "emissor_segmento": "S1", "indexador": "cdi",
                 "percentual_cdi": 0.90, "vencimento_ano": 2027, "isento_ir": True},
                regras, parametros, ANO_REFERENCIA)
    assert r["caracteristicas"]["aliquota_ir"] == 0.175
    assert r["caracteristicas"]["percentual_cdi_bruto_equiv"] == pytest.approx(1.090909, abs=1e-6)
    assert r["veredito"] == "recomenda_com_condicao"
    assert r["objetivo"] == "objetivos com data"


def test_campos_ausentes_nao_quebram(regras, parametros):
    r = avaliar({}, regras, parametros, ANO_REFERENCIA)
    assert r["veredito"] == "sem_regra_aplicavel"
    assert r["regras_disparadas"] == []
