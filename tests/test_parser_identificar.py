"""Leitura + base simulada -> ativo, lista para escolher ou resposta honesta. Usa a base de test_ponta_a_ponta."""
from datetime import date

import pytest

from src.analise import analisar
from src.parser.emissor import procurar
from src.parser.identificar import NENHUM
from tests.test_ponta_a_ponta import EMISSORES, HOJE, BaseSimulada, _titulo


@pytest.fixture
def base(linhas_regras, linhas_parametros):
    return BaseSimulada(linhas_regras, linhas_parametros, {"tesouro": [
        _titulo("Tesouro Prefixado com Juros Semestrais", "tesouro_prefixado_juros_semestrais", "prefixado", date(2035, 1, 1)),
        _titulo("Tesouro Renda+ Aposentadoria Extra", "tesouro_renda", "ipca", date(2084, 12, 15)),
        _titulo("Tesouro Prefixado", "tesouro_prefixado", "prefixado", date(2026, 1, 1)),
    ]})


def _rotulos(r):
    return [c["rotulo"] for c in r["candidatos"]]


# --- emissor

@pytest.mark.parametrize("nome, aceito, candidatos", [
    ("Aurora", "90000001", 0), ("BANCO AURORA S.A.", "90000001", 0), ("Horizonte Comercial", "90000006", 0),
    ("Horizonte", None, 2), ("Aurora Pequeno", None, 1), ("Aurorra", None, 1), ("Xablau", None, 0), ("", None, 0),
    ("Banco", None, 0),
])
def test_emissor_so_e_aceito_com_nome_igual(nome, aceito, candidatos):
    r = procurar(nome, EMISSORES)
    assert (r["emissor"] and r["emissor"]["cnpj_raiz"]) == aceito and len(r["candidatos"]) == candidatos


def test_escolha_do_emissor_define_o_segmento_e_nenhum_fica_sem_dados(base):
    texto = "CDB Banco Horizonte 110% CDI 2028"
    r = analisar(texto, base, HOJE)
    vereditos = {c["rotulo"]: analisar(texto, base, HOJE, escolha=c["escolha"])["avaliacao"]["veredito"]
                 for c in r["candidatos"]}
    assert vereditos == {"BANCO HORIZONTE COMERCIAL S.A.": "recomenda", "BANCO HORIZONTE DO SUL S.A.": "nao_recomenda"}
    nenhum = analisar(texto, base, HOJE, escolha=NENHUM)
    assert nenhum["avaliacao"]["veredito"] == "nao_recomenda"
    assert nenhum["mensagem"].startswith("Não encontrei dados de Banco Horizonte na base")


def test_distribuidor_nunca_empresta_o_segmento(base):
    for texto in ("CDB Xablau 120% CDI 2029 pela Aurora", "CDB Xablau na Aurora 120% CDI 2029", "CDB 120% CDI 2029 pela Aurora"):
        r = analisar(texto, base, HOJE)
        assert r["caracteristicas"]["emissor_segmento"] is None and r["avaliacao"]["veredito"] == "nao_recomenda"


# --- Tesouro

def test_tesouro_nao_confunde_a_versao_com_cupom(base):
    assert analisar("Tesouro IPCA+ 2032", base, HOJE)["caracteristicas"]["tipo"] == "tesouro_ipca"
    com = analisar("Tesouro IPCA+ 2032 com juros semestrais", base, HOJE)
    assert com["caracteristicas"]["tipo"] == "tesouro_ipca_juros_semestrais"


@pytest.mark.parametrize("texto, rotulo", [
    ("Tesouro Prefixado 2035", "Tesouro Prefixado com Juros Semestrais, vence em 01/01/2035"),
    ("Tesouro Renda+ 2065", "Tesouro Renda+ Aposentadoria Extra, vence em 15/12/2084"),
    ("tesoro selic", "Tesouro Selic, vence em 01/03/2028"),
    ("Tesouro Selic 15/09/2028", "Tesouro Selic, vence em 01/03/2028"),
    ("IPCA+ 2032", "Tesouro IPCA+, vence em 15/08/2032"),
])
def test_tesouro_na_duvida_pergunta(texto, rotulo, base):
    r = analisar(texto, base, HOJE)
    assert r["status"] == "escolher" and _rotulos(r) == [rotulo] and r["avaliacao"] is None
    assert analisar(texto, base, HOJE, escolha=r["candidatos"][0]["escolha"])["caracteristicas"]["fonte_dados"] == "base"


def test_tesouro_vencido_usa_a_data_da_base(base):
    r = analisar("Tesouro Prefixado 2026", base, HOJE)
    assert r["caracteristicas"]["vencido"] is True and r["avaliacao"]["veredito"] == "nao_recomenda"


# --- FII, ação e código desconhecido

def test_final_11_fora_da_base_nao_supoe_classe(base):
    r = analisar("WXKY11", base, HOJE)
    assert r["caracteristicas"]["classe"] is None and r["avaliacao"]["veredito"] == "sem_regra_aplicavel"
    assert any("FII, ETF ou unit" in a for a in r["avisos"])
    informado = analisar("FII WXKY11 de papel", base, HOJE)
    assert informado["caracteristicas"]["classe"] == "fii" and informado["caracteristicas"]["tipo_fii"] == "papel"


def test_acao_avisa_que_nao_confirmou_o_codigo(base):
    r = analisar("QWRT3", base, HOJE)
    assert r["avaliacao"]["veredito"] == "recomenda_com_condicao"
    assert r["mensagem"].startswith("Não encontrei dados de QWRT3") and any("Não confirmei" in a for a in r["avisos"])


def test_codigo_sem_numero_e_nome_de_fii_viram_lista_ou_achado(base):
    assert _rotulos(analisar("ZQTJ", base, HOJE)) == ["ZQTJ11 - FII GALPOES SIMULADOS"]
    assert analisar("fii galpoes simulados", base, HOJE)["caracteristicas"]["fonte_dados"] == "base"


# --- fundo

def test_fundo_por_cnpj_e_por_nome_sem_a_palavra_fundo(base):
    assert analisar("90.000.004/0001-00", base, HOJE)["nome"] == "HORIZONTE FI RF CREDITO PRIVADO"
    assert analisar("horizonte plus", base, HOJE)["status"] == "escolher"


def test_fundo_so_com_caracteristicas(base):
    r = analisar("fundo multimercado", base, HOJE)
    assert r["status"] == "identificado" and r["avaliacao"]["veredito"] == "nao_recomenda"
    di = analisar("fundo DI D+0 do Aurora", base, HOJE)
    assert di["avaliacao"]["objetivo"] == "reserva de emergência" and any("confirme" in a for a in di["avisos"])


def test_a_base_vence_o_texto_e_avisa(base):
    texto = "fundo Horizonte crédito privado liquidez D+0"
    r = analisar(texto, base, HOJE, escolha=analisar(texto, base, HOJE)["candidatos"][0]["escolha"])
    assert r["caracteristicas"]["liquidez_dias"] == 30 and any("liquidez_dias" in a for a in r["avisos"])


# --- outros

@pytest.mark.parametrize("texto, veredito", [
    ("poupança", "nao_recomenda"), ("rende fácil do Aurora", "nao_recomenda"), ("COE de dólar", "nao_recomenda"),
    ("previdência privada", "recomenda_com_condicao"), ("dólar", "recomenda_com_condicao"),
    ("dólar para reserva de emergência", "nao_recomenda"),  # pela regra da 4.2, não pela de dólar
])
def test_produtos_sem_base(texto, veredito, base):
    assert analisar(texto, base, HOJE)["avaliacao"]["veredito"] == veredito


def test_dois_ativos_viram_lista_e_a_escolha_analisa_um(base):
    r = analisar("LCI Aurora 90% do CDI 2029 x CDB Aurora 110% do CDI 2029", base, HOJE)
    assert r["status"] == "escolher" and len(r["candidatos"]) == 2
    lci = analisar(r["texto"], base, HOJE, escolha=r["candidatos"][0]["escolha"])
    assert lci["caracteristicas"]["tipo"] == "lci" and lci["caracteristicas"]["percentual_cdi"] == 0.9


@pytest.mark.parametrize("texto", ["", None, 42, "💸", "asdf qwerty", "bom dia", "reserva de emergência", "110% do CDI",
                                   "11.111.111/1111-11", "LCI/LCA 90% CDI"])
def test_sem_ativo_resposta_honesta_e_sem_veredito(texto, base):
    r = analisar(texto, base, HOJE)
    assert r["status"] == "nao_identificado" and r["avaliacao"] is None
    assert r["mensagem"].startswith("Não identifiquei") and r["avisos"]


def test_tela_vence_o_texto(base):
    r = analisar("CDB Aurora 110% CDI objetivo em 3 anos", base, HOJE, prazo_objetivo_anos=0)
    assert r["caracteristicas"]["prazo_objetivo_anos"] == 0


def test_falha_de_consulta_propaga(base):
    """Banco fora do ar não pode virar "não encontrei"."""
    def falha():
        raise ConnectionError("warehouse")
    base.emissores = falha
    with pytest.raises(ConnectionError):
        analisar("CDB Aurora 110% CDI", base, HOJE)


# --- defeitos achados com os catálogos reais (13/12/2026)

def _inst(n, nome, segmento, aliases=None):
    return {"cnpj_raiz": str(n), "nome": nome, "nome_busca": nome, "aliases": aliases, "emissor_segmento": segmento}


# Nomes no formato do cadastro do BCB, com as palavras genéricas que causaram a lista errada.
CADASTRO = [
    _inst(1, "BMX SOCIEDADE DE CREDITO AO MICROEMPREENDEDOR E A EMPRESA DE PEQUENO PORTE LTDA", "S5"),
    _inst(2, "COOPERATIVA DE CREDITO DO RIO GRANDE DO SUL", "S4"), _inst(3, "COOPERATIVA DE CREDITO DE BELO HORIZONTE", "S5"),
    _inst(4, "NORTE FINANCEIRA S A SOCIEDADE DE CREDITO FINANCIAMENTO E INVESTIMENTO", "S4"),
    _inst(5, "BANCO DE INVESTIMENTO LESTE DO BRASIL S A", "S3"),
    _inst(6, "BANCO GIGANTE DO BRASIL S A", "S1", "BANCO DO BRASIL|GIGANTE"),
    _inst(7, "BANCO CENTAURO UNIAO S A", "S1", "CENTAURO"),
]


@pytest.mark.parametrize("nome", [
    "Banco Pequeno S.A.", "Banco Pequeno", "Banco Grande", "Banco Novo", "Banco Digital Alfa", "Financeira Sul",
    "Crédito Rápido", "Banco de Investimento", "Cooperativa Estrela", "Banco Grande do Brasil", "Horizonte"])
def test_nome_inventado_nao_vira_banco_nem_lista_sem_relacao(nome, linhas_regras, linhas_parametros):
    assert procurar(nome, CADASTRO) == {"emissor": None, "candidatos": [], "total": 0}
    base = BaseSimulada(linhas_regras, linhas_parametros)
    base.emissores = lambda: CADASTRO
    r = analisar(f"CDB {nome} 130% CDI vencimento 2028", base, HOJE)
    assert r["status"] == "identificado" and r["avaliacao"]["veredito"] == "nao_recomenda"
    assert r["caracteristicas"]["emissor_segmento"] is None


@pytest.mark.parametrize("nome, aceito, candidatos", [
    ("Banco do Brasil", "6", []), ("Gigante", "6", []), ("Centauro", "7", []),
    ("Norte", None, ["4"]),          # o nome começa por ela: pode ser esta, e o usuário confirma
    ("Uniao", None, ["7"]),          # parte do nome de emissora com apelido
    ("Centauro Pequeno", None, ["7"]), ("Rio Grande do Sul", None, ["2"]),
])
def test_casamento_com_relacao_continua(nome, aceito, candidatos):
    r = procurar(nome, CADASTRO)
    assert (r["emissor"] and r["emissor"]["cnpj_raiz"]) == aceito
    assert [c["cnpj_raiz"] for c in r["candidatos"]] == candidatos


def test_todo_nome_do_cadastro_acha_a_propria_instituicao():
    for e in CADASTRO + EMISSORES:
        assert procurar(e["nome"], CADASTRO + EMISSORES)["emissor"] is e


@pytest.fixture
def base_educa(linhas_regras, linhas_parametros):
    return BaseSimulada(linhas_regras, linhas_parametros, {"tesouro": [
        _titulo("Tesouro Educa+", "tesouro_educa", "ipca", date(ano, 12, 15)) for ano in range(2030, 2048)]})


def test_data_completa_vai_direto_ao_titulo(base_educa):
    r = analisar("Tesouro Educa+ 15/12/2035", base_educa, HOJE)
    assert r["status"] == "identificado" and r["vencimento"] == date(2035, 12, 15)
    assert r["caracteristicas"]["fonte_dados"] == "base"


def test_data_completa_sem_titulo_cai_na_lista(base_educa):
    r = analisar("Tesouro Selic 10/10/2030", base_educa, HOJE)
    assert r["status"] == "escolher" and _rotulos(r) == ["Tesouro Selic, vence em 01/03/2028"]
    assert any("esta data" in a for a in r["avisos"])
    nenhum = analisar("Tesouro Selic 10/10/2030", base_educa, HOJE, escolha=NENHUM)
    assert nenhum["avaliacao"]["veredito"] == "recomenda_com_condicao"  # fora da base: D44


@pytest.mark.parametrize("texto, mostrados, total", [("Tesouro Educa+", 12, "18 títulos"), ("Tesouro Educa+ 2046", 2, "2 títulos"),
                                                     ("Tesouro Educa+ 2047", 1, "1 título ")])
def test_lista_do_tesouro_avisa_o_total(texto, mostrados, total, base_educa):
    r = analisar(texto, base_educa, HOJE)
    assert len(r["candidatos"]) == mostrados and any(a.startswith(total) for a in r["avisos"])
    assert any("mostro 12" in a for a in r["avisos"]) is (mostrados == 12)
