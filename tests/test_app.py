"""Tela do app com a consulta simulada (AppTest, sem Databricks)."""
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

import src.consulta
import src.data.db
from src.analise import analisar
from src.data.db import FalhaNaBase
from src.engine import ConfiguracaoInvalida

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")
BANCOS = [{"cnpj_raiz": str(i), "nome": f"BANCO {n} S.A.", "nome_busca": f"BANCO {n}", "aliases": n, "emissor_segmento": s,
           "ano_mes": "202609"} for i, (n, s) in enumerate([("ALFAGRANDE", "S1"), ("BETAMEDIO", "S3"), ("BETAMEDIO SUL", "S4")])]
FII = {"ticker": "ABCD11", "nome": "FII FICTICIO", "nome_busca": "FICTICIO", "classe": "fii", "tipo_fii": "tijolo",
       "tipo_motivo": "composicao_do_ativo", "pct_tijolo": 0.95, "n_imoveis": 20, "n_inquilinos": 40, "n_regioes": 5,
       "preco": 100.0, "proventos_12m": 9.0, "dy_12m": 0.09, "data_ultimo_negocio": date(2026, 12, 11)}


def historico_fii():
    dias = pd.date_range("2025-12-11", "2026-12-11", freq="B")
    subida = pd.DataFrame({"data": dias, "valor": [100 + i / 10 for i in range(len(dias))]})
    calculada = {"janela_meses": 12, "data_ref": date(2026, 12, 11), "data_inicio": date(2025, 12, 11), "rentabilidade": 0.26,
                 "rentabilidade_benchmark": 0.05, "motivo_nulo": None}
    curta = [{"janela_meses": m, "data_ref": date(2026, 12, 11), "data_inicio": None, "rentabilidade": None,
              "rentabilidade_benchmark": None, "motivo_nulo": "historico_insuficiente"} for m in (24, 36)]
    return {"janelas": [calculada, *curta], "pontos": subida, "benchmark": "ifix_proxy",
            "pontos_benchmark": subida.assign(periodicidade="diaria")}


class Base:
    def __init__(self, regras, parametros):
        self.regras, self.parametros = lambda: regras, lambda: parametros

    emissores = staticmethod(lambda: BANCOS)
    fiis = staticmethod(lambda: [FII])
    titulos_tesouro = fundos = staticmethod(lambda: [])
    termos_busca = staticmethod(dict)


@pytest.fixture
def tela(monkeypatch, linhas_regras, linhas_parametros):
    extras, chamadas = {}, []

    def consultar(texto, hoje, escolha=None, prazo=None, perfil=None):
        chamadas.append((texto, escolha, prazo, perfil))
        r = analisar(texto, Base(linhas_regras, linhas_parametros), date(2026, 12, 13), escolha, prazo, perfil)
        tem = r["avaliacao"] and r["caracteristicas"].get("classe") == "fii" and r["dados"]
        return {**r, "historico": historico_fii() if tem else None, "historico_falhou": False, "auditada": True, **extras}
    monkeypatch.setattr(src.consulta, "consultar", consultar)
    t = AppTest.from_file(APP, default_timeout=60).run()
    t.extras, t.chamadas = extras, chamadas
    return t


def analisar_na_tela(t, texto):
    t.text_input[0].set_value(texto)
    next(b for b in t.button if b.label == "Analisar").click().run()
    assert not t.exception
    return t


def textos(t) -> str:
    return "\n".join(str(x.value) for g in (t.markdown, t.caption, t.success, t.warning, t.error, t.info, t.subheader) for x in g)


def test_aviso_de_aba_publica_junto_ao_campo(tela):
    assert any("pública" in c.value and "dados pessoais" in c.value for c in tela.caption)


def test_recomenda_mostra_objetivo_regras_e_grafico_com_motivo_das_janelas_nulas(tela):
    t = analisar_na_tela(tela, "ABCD11")
    assert t.success[0].value.startswith("### ✅ Recomenda") and "Serve para" in t.success[0].value
    assert "Regras que decidiram" in textos(t) and t.metric[0].value == "9,00%"
    janelas = next(d.value for d in t.dataframe if "Janela" in d.value)
    assert list(janelas["Ativo"]) == ["26,0%", "sem cálculo", "sem cálculo"]
    assert "mais curto" in janelas["Período ou motivo"][1]
    assert t.get("plotly_chart")


def test_nao_recomenda_mostra_alternativa_e_sem_historico(tela):
    t = analisar_na_tela(tela, "CDB Banco Desconhecidissimo 130% CDI vencimento 2028")
    assert t.error[0].value.startswith("### ⛔ Não recomenda")
    assert "O que a filosofia aceita no lugar" in textos(t) and "Não encontrei dados de" in textos(t)
    assert "Sem histórico de preço na base" in textos(t) and not t.get("plotly_chart")


def test_escolher_mostra_candidatos_e_nenhum_e_passa_a_escolha(tela):
    t = analisar_na_tela(tela, "CDB Betamedi 100% CDI liquidez diaria")
    assert t.radio[0].options[-1] == "NENHUM destes" and len(t.radio[0].options) >= 2
    t.radio[0].set_value(len(t.radio[0].options) - 1)
    next(b for b in t.button if b.label == "Analisar este").click().run()
    assert not t.exception and t.chamadas[-1][1] == {"tipo": "nenhum"} and t.error


def test_sem_regra_nunca_aparece_como_recomendacao(tela):
    t = analisar_na_tela(tela, "WXYZ11")
    assert "A filosofia não tem regra para este caso" in t.info[0].value
    assert not t.success and not t.warning and "Características lidas" in textos(t)


AVISO_ACAO = "não avalia os três filtros da regra de ações"


def test_acao_com_condicao_avisa_que_os_tres_filtros_nao_sao_avaliados(tela):
    t = analisar_na_tela(tela, "WXYZ3")
    assert any("Recomenda com condição" in w.value for w in t.warning)
    assert any(AVISO_ACAO in w.value for w in t.warning)


def test_acao_reprovada_nao_mostra_o_aviso(tela):
    tela.selectbox[0].set_value("1 ano")
    t = analisar_na_tela(tela, "WXYZ3")
    assert t.error[0].value.startswith("### ⛔ Não recomenda") and AVISO_ACAO not in textos(t)


def test_fii_nao_mostra_o_aviso_de_acao(tela):
    t = analisar_na_tela(tela, "ABCD11")
    assert t.success and AVISO_ACAO not in textos(t)


def test_isento_mostra_equivalente_prazo_e_compara_com_cdb_sem_consultar_de_novo(tela):
    t = analisar_na_tela(tela, "LCI Banco Alfagrande 90% CDI vencimento 2029")
    assert t.metric[0].value == "105,9% do CDI" and "3 ano(s)" in textos(t)
    t.number_input[0].set_value(110.0).run()
    assert "o CDB" in textos(t) and len(t.chamadas) == 1
    t.number_input[0].set_value(100.0).run()
    assert "o isento**" in textos(t)


def test_prazo_e_perfil_vao_para_a_analise(tela):
    tela.selectbox[0].set_value("Reserva de emergência")
    tela.selectbox[1].set_value("Iniciante")
    t = analisar_na_tela(tela, "CDB Banco Alfagrande 100% CDI liquidez diaria")
    assert t.chamadas[-1][2:] == (0, "iniciante")


@pytest.mark.parametrize("texto", ["", "   ", "asdf qwer", "$$$ **x** [a](b)", "🙂", "CDB ou LCI ou LCA"])
def test_entrada_estranha_nunca_quebra(tela, texto):
    analisar_na_tela(tela, texto)


@pytest.mark.parametrize("erro, frase", [(FalhaNaBase("host secreto"), "Não consegui consultar a base agora"),
                                         (ConfiguracaoInvalida(["detalhe secreto"]), "erro de configuração"),
                                         (KeyError("campo secreto"), "Algo deu errado")])
def test_falha_vira_frase_e_nao_detalhe(tela, monkeypatch, erro, frase):
    def falha(*a, **k):
        raise erro
    monkeypatch.setattr(src.consulta, "consultar", falha)
    t = analisar_na_tela(tela, "ABCD11")
    assert frase in t.error[0].value and "secreto" not in textos(t) and "Não encontrei" not in textos(t)


def test_falha_no_historico_e_na_auditoria_mantem_o_veredito(tela):
    tela.extras.update(historico=None, historico_falhou=True, auditada=False)
    t = analisar_na_tela(tela, "ABCD11")
    assert t.success and "Não consegui consultar o histórico" in textos(t) and "não foi registrada" in textos(t)


LINHA_AUDITORIA = {"quando": "13/12/2026 10:00:00", "entrada": "CDB X", "status": "identificado", "veredito": "nao_recomenda",
                   "objetivo": None, "caracteristicas": "{}", "regras": '[{"secao": "4.3", "nome": "Regra"}]'}


@pytest.mark.parametrize("linhas, contagem, ocultas", [
    (pd.DataFrame([LINHA_AUDITORIA] * 6), pd.DataFrame({"n": [3]}), 3),
    (pd.DataFrame(columns=list(LINHA_AUDITORIA)), pd.DataFrame({"n": [2]}), 2),
    (pd.DataFrame(columns=list(LINHA_AUDITORIA)), pd.DataFrame({"n": [0]}), 0),
    (pd.DataFrame(), pd.DataFrame(), 0),
], ids=["linhas_e_ocultas", "so_ocultas", "nenhuma_linha", "base_vazia"])
def test_aba_auditoria_com_a_recentes_real(tela, monkeypatch, linhas, contagem, ocultas):
    """Só a consulta ao banco é falsa: recentes() e a tela são as de verdade, e precisam concordar no formato."""
    pedidos = []

    def consulta_falsa(sql, params=None):
        pedidos.append(sql)
        return contagem if "count(*)" in sql else linhas

    @contextmanager
    def conexao():
        yield SimpleNamespace(query=consulta_falsa)  # sem execute: se a aba tentasse gravar, falharia
    monkeypatch.setattr(src.data.db, "conexao", conexao)
    tela.session_state["abas"] = "Auditoria"
    tela.run()
    assert not tela.exception and not tela.error
    assert [x for x in pedidos if "count(*)" not in x and "status = 'identificado'" in x]
    legendas = [c.value for c in tela.caption if "Consultas ocultas" in c.value]
    assert len(legendas) == (1 if ocultas else 0) and all(f"ocultas: {ocultas}." in x for x in legendas)
    if len(linhas):
        mostrada = tela.dataframe[0].value
        assert len(mostrada) == len(linhas)
        assert mostrada.iloc[0]["Veredito"] == "⛔ Não recomenda" and mostrada.iloc[0]["Regras"] == "4.3 Regra"
    else:
        assert not tela.dataframe and any("Nenhuma consulta com ativo identificado" in x.value for x in tela.info)


def test_falha_ao_montar_a_tela_vira_frase(monkeypatch):
    import app.tela

    def falha():
        raise ImportError("caminho secreto")
    monkeypatch.setattr(app.tela, "mostrar", falha)
    t = AppTest.from_file(APP, default_timeout=60).run()
    assert not t.exception and "não conseguiu abrir" in t.error[0].value and "secreto" not in textos(t)
