"""Uma consulta do app: conexão única, histórico e auditoria. Sem Databricks."""
import json
from contextlib import contextmanager
from datetime import date

import pandas as pd
import pytest

from src import consulta
from src.data import auditoria, db, historico

HOJE = date(2026, 12, 13)
EMISSOR = {"cnpj_raiz": "1", "nome": "BANCO FICTICIO S.A.", "nome_busca": "BANCO FICTICIO", "aliases": "FICTICIO",
           "emissor_segmento": "S1", "ano_mes": "202609"}


class SessaoFalsa:
    def __init__(self, regras, parametros, falhar=()):
        self.tabelas = {"gold.regras": regras, "gold.parametros": parametros, "gold.ref_emissores": [EMISSOR]}
        self.falhar, self.gravadas, self.consultas = falhar, [], []

    def query(self, sql, params=None):
        self.consultas.append(sql)
        if any(t in sql for t in self.falhar):
            raise db.FalhaNaBase("simulada")
        return pd.DataFrame(next((linhas for t, linhas in self.tabelas.items() if t in sql), []))

    def execute(self, sql, params=None):
        if any(t in sql for t in self.falhar):
            raise db.FalhaNaBase("simulada")
        self.gravadas.append(params)


@pytest.fixture
def abrir(monkeypatch, linhas_regras, linhas_parametros):
    def _abrir(**k):
        sessao, abertas = SessaoFalsa(linhas_regras, linhas_parametros, **k), []

        @contextmanager
        def conexao():
            abertas.append(1)
            yield sessao
        monkeypatch.setattr(consulta, "conexao", conexao)
        sessao.abertas = abertas
        return sessao
    return _abrir


TEXTO = "CDB Banco Ficticio 100% CDI liquidez diaria"


def test_uma_conexao_e_uma_linha_de_auditoria(abrir):
    s = abrir()
    r = consulta.consultar(TEXTO, HOJE, prazo=0)
    assert len(s.abertas) == 1 and len(s.gravadas) == 1 and r["auditada"]
    g = s.gravadas[0]
    assert g["entrada"] == TEXTO and g["status"] == "identificado" and g["veredito"] == r["avaliacao"]["veredito"]
    assert json.loads(g["caracteristicas"])["prazo_objetivo_anos"] == 0
    assert [x["regra_id"] for x in json.loads(g["regras"])] == [x["regra_id"] for x in r["avaliacao"]["regras_disparadas"]]
    assert r["historico"] is None and not r["historico_falhou"]  # renda fixa bancária não tem histórico


def test_falha_na_auditoria_nao_derruba_a_resposta(abrir):
    abrir(falhar=("gold.auditoria",))
    r = consulta.consultar(TEXTO, HOJE)
    assert r["avaliacao"]["veredito"] and r["auditada"] is False


def test_falha_no_historico_nao_derruba_o_veredito(abrir):
    s = abrir(falhar=("fii_rentabilidade", "fii_historico", "benchmarks"))
    s.tabelas["gold.fii"] = [{"ticker": "ABCD11", "classe": "fii", "tipo_fii": "tijolo", "nome": "X", "nome_busca": "X"}]
    r = consulta.consultar("ABCD11", HOJE)
    assert r["avaliacao"]["veredito"] and r["historico_falhou"] and r["auditada"]


def test_falha_na_base_propaga_e_nunca_vira_nao_encontrei(abrir):
    abrir(falhar=("gold.ref_emissores",))
    with pytest.raises(db.FalhaNaBase):
        consulta.consultar(TEXTO, HOJE)


def test_texto_nao_entendido_tambem_e_auditado_sem_veredito(abrir):
    s = abrir()
    consulta.consultar("? " * 400, HOJE)
    g = s.gravadas[0]
    assert len(g["entrada"]) == auditoria.MAX_ENTRADA
    assert g["status"] == "nao_identificado" and (g["veredito"], g["objetivo"], g["regras"]) == (None, None, None)


def test_conexao_converte_erro_e_fecha_mesmo_com_falha(monkeypatch):
    class Cursor:
        description = None
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def execute(self, *a): raise OSError("host interno")

    class Conexao:
        fechada = 0
        def cursor(self): return Cursor()
        def close(self):
            Conexao.fechada += 1
            raise OSError("erro ao fechar")

    monkeypatch.setattr(db, "_config", dict)
    monkeypatch.setattr(db.sql, "connect", lambda **k: Conexao())
    with pytest.raises(db.FalhaNaBase) as e:
        db.query("SELECT 1")
    assert "host interno" not in str(e.value) and Conexao.fechada == 1


def test_tesouro_le_o_historico_pela_chave_e_nao_pelo_nome():
    pedidos = []
    historico.ler("tesouro", {"tipo_titulo": "Tipo", "vencimento": date(2030, 1, 1), "titulo": "Nome", "benchmark": "cdi"},
                  HOJE, lambda sql, p: pedidos.append((sql, p)) or pd.DataFrame())
    assert len(pedidos) == 3 and not any("Nome" in str(p) for _, p in pedidos)
    assert historico.ler("acao", {}, HOJE, None) is None


@pytest.mark.parametrize("texto, prazo", [(TEXTO, 0), (TEXTO + " para reserva de emergência", None)])
def test_reserva_segue_o_parametro_da_base(abrir, linhas_parametros, texto, prazo):
    next(p for p in linhas_parametros if p["chave"] == "prazo_reserva_anos")["valor"] = "1"
    abrir()
    r = consulta.consultar(texto, HOJE, prazo=prazo)
    assert r["avaliacao"]["caracteristicas"]["prazo_objetivo_anos"] == 1
    assert r["avaliacao"]["objetivo"] == "reserva de emergência"
