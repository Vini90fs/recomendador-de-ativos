"""Funções puras do ETL de fundos (etl/lib/fundos.py). Sem rede e sem Spark; nomes e CNPJs fictícios."""
import io
import zipfile
from datetime import date, timedelta

import pandas as pd
import pytest

from etl.lib import dq
from etl.lib import fundos as F
from etl.lib.transforma import FormatoInesperado
from tests.conftest import SEEDS

EXPANSOES = {"RF": "RENDA FIXA", "FUNDO": "", "DE": "", "INVESTIMENTO": ""}


def _zip(**arquivos: str) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for nome, texto in arquivos.items():
            z.writestr(nome.replace("__", "."), texto.encode("latin-1"))
    return b.getvalue()


def _classe(**kw) -> dict:
    base = {"id_registro_fundo": "1", "id_registro_classe": "10", "cnpj_classe": "00000000000001",
            "data_registro": "2025-01-01", "data_constituicao": "2025-01-01",
            "tipo_classe": "Classes de Cotas de Fundos FIF", "denominacao_social": "Fundo Alfa RF",
            "situacao": "Em Funcionamento Normal", "classificacao": "Renda Fixa", "indicador_desempenho": "DI de um dia",
            "classe_cotas": "N", "classificacao_anbima": "", "forma_condominio": "Aberto", "exclusivo": "N",
            "publico_alvo": "Público Geral"}
    return {**base, **kw}


def _sub(**kw) -> dict:
    base = {"id_registro_classe": "10", "id_subclasse": "S1", "denominacao_social": "Subclasse A",
            "situacao": "Em Funcionamento Normal", "forma_condominio": "Aberto", "exclusivo": "N",
            "publico_alvo": "Qualificado"}
    return {**base, **kw}


def _extrato(**kw) -> dict:
    base = {"cnpj_fundo_classe": "00.000.000/0000-01", "dt_comptc": "2025-03-01", "qt_dia_conversao_cota": "0",
            "qt_dia_resgate_cotas": "", "qt_dia_pagto_resgate": "0", "tp_dia_pagto_resgate": "DIAS ÚTEIS"}
    return {**base, **kw}


def _fundo(**kw) -> dict:
    base = {"id_registro_fundo": "1", "cnpj_fundo": "00000000000001", "data_constituicao": "2010-05-01",
            "situacao": "Em Funcionamento Normal", "cnpj_administrador": "00000000000091", "administrador": "Adm",
            "tipo_pessoa_gestor": "PJ", "cpf_cnpj_gestor": "00000000000092", "gestor": "Gestora"}
    return {**base, **kw}


def _silver(parametros, classes, subs=(), extratos=(), fundos=None) -> pd.DataFrame:
    reg = {"registro_fundo": pd.DataFrame(fundos or [_fundo()]), "registro_classe": pd.DataFrame(classes),
           "registro_subclasse": pd.DataFrame(list(subs) or [], columns=list(_sub()))}
    return F.silver_fundos(reg, pd.DataFrame(list(extratos) or [], columns=list(_extrato())), parametros, EXPANSOES)


# ---------------------------------------------------------------- leitura

def test_meses_cobrem_36_meses_com_folga():
    m = F.meses_informe(date(2026, 12, 12))
    assert (len(m), m[0], m[-1]) == (38, "202311", "202612")


def test_inicio_do_mes_nao_pede_arquivo_que_ainda_nao_existe():
    assert F.meses_informe(date(2027, 1, 3))[-1] == "202612"


ANTIGO = "TP_FUNDO;CNPJ_FUNDO;DT_COMPTC;VL_QUOTA;VL_PATRIM_LIQ;NR_COTST\nFI;00.000.000/0000-01;2023-11-01;1.5;100;3\n"


def test_informe_antigo_e_novo_dao_as_mesmas_colunas():
    novo = ("TP_FUNDO_CLASSE;CNPJ_FUNDO_CLASSE;ID_SUBCLASSE;DT_COMPTC;VL_QUOTA;VL_PATRIM_LIQ;NR_COTST\n"
            "CLASSES - FIF;00.000.000/0000-01;S1;2025-11-03;1.5;100;3\n")
    a = F.ler_informe(_zip(a__csv=ANTIGO), "202311", {"00000000000001"})
    b = F.ler_informe(_zip(a__csv=novo), "202511", {"00000000000001"})
    assert list(a.columns) == list(b.columns)
    assert (a.loc[0, "id_subclasse"], b.loc[0, "id_subclasse"]) == ("", "S1")


@pytest.mark.parametrize("conteudo, mes, cnpjs, erro", [
    (b"nao e zip", "202311", {"00000000000001"}, "não é um zip"),
    (_zip(a__csv=ANTIGO), "202312", {"00000000000001"}, "datas fora do mês"),
    (_zip(a__csv=ANTIGO), "202311", {"00000000000009"}, "nenhum fundo do universo"),
    (_zip(a__csv=ANTIGO, b__csv=ANTIGO), "202311", {"00000000000001"}, "esperado 1 arquivo"),
    (_zip(a__csv=ANTIGO.replace("VL_QUOTA", "COTA")), "202311", {"00000000000001"}, "colunas ausentes"),
    (_zip(a__csv=ANTIGO.splitlines()[0] + "\n"), "202311", {"00000000000001"}, "sem linhas"),
])
def test_informe_fora_do_formato_falha(conteudo, mes, cnpjs, erro):
    with pytest.raises(FormatoInesperado, match=erro):
        F.ler_informe(conteudo, mes, cnpjs)


def test_registro_sem_um_dos_arquivos_falha():
    with pytest.raises(FormatoInesperado, match="sem registro_fundo.csv"):
        F.ler_registro(_zip(registro_classe__csv="a;b\n1;2\n"))


# ---------------------------------------------------------------- universo e características

@pytest.mark.parametrize("campo, valor", [
    ("situacao", "Cancelado"), ("tipo_classe", "Classes de Cotas de Fundos FIDC"), ("classificacao", "FMP-FGTS"),
    ("classificacao", ""), ("exclusivo", "S"), ("publico_alvo", "Profissional"), ("publico_alvo", ""),
])
def test_universo_deixa_de_fora(campo, valor):
    outro = _classe(cnpj_classe="00000000000002", id_registro_classe="11")
    u = F.universo(pd.DataFrame([outro, _classe(**{campo: valor})]), pd.DataFrame([], columns=list(_sub())))
    assert list(u["fundo_id"]) == ["00000000000002"]


def test_universo_vazio_falha():
    with pytest.raises(FormatoInesperado, match="nenhum fundo no universo"):
        F.universo(pd.DataFrame([_classe(situacao="Novo nome")]), pd.DataFrame([], columns=list(_sub())))


@pytest.mark.parametrize("campo, valor", [("exclusivo", "Sim"), ("publico_alvo", "Varejo"), ("classe_cotas", "Sim"),
                                          ("forma_condominio", "Misto")])
def test_valor_novo_da_cvm_falha_em_vez_de_virar_dado_ausente(campo, valor):
    with pytest.raises(FormatoInesperado, match=f"valores novos em {campo}"):
        F.universo(pd.DataFrame([_classe(**{campo: valor})]), pd.DataFrame([], columns=list(_sub())))
    if campo in _sub():
        with pytest.raises(FormatoInesperado, match=f"registro_subclasse: valores novos em {campo}"):
            F.universo(pd.DataFrame([_classe()]), pd.DataFrame([_sub(**{campo: valor})]))


def test_coluna_sem_dado_em_todos_os_fundos_e_falha(parametros):
    """Um fundo com prazo e outro sem: AVISO. Nenhum com prazo: FALHA, a gold anterior fica."""
    classes = [_classe(), _classe(cnpj_classe="00000000000002", id_registro_classe="11")]
    def resultado(extratos):
        linhas = dq.checar_fundos_cadastro(_silver(parametros, classes, extratos=extratos))
        return {x["checagem"]: x["resultado"] for x in linhas}["liquidez_dias_sem_dado"]
    assert resultado([_extrato()]) == dq.AVISO
    assert resultado([]) == dq.FALHA


def test_classe_com_subclasses_vira_uma_linha_por_subclasse_e_o_publico_vem_da_subclasse(parametros):
    s = _silver(parametros, [_classe(publico_alvo="", exclusivo="")], extratos=[_extrato()],
                subs=[_sub(), _sub(id_subclasse="S2", publico_alvo="Profissional"), _sub(id_subclasse="S3", exclusivo="S")])
    assert list(s["fundo_id"]) == ["00000000000001-S1"]
    assert s.loc[0, "publico_alvo"] == "qualificado"
    assert s.loc[0, "nome"] == "Fundo Alfa RF - Subclasse A"
    assert s.loc[0, "liquidez_dias"] is None  # o extrato é da classe, a subclasse pode ter outro prazo


def test_cnpj_repetido_fica_o_registro_mais_recente(parametros):
    s = _silver(parametros, [_classe(id_registro_classe="11", data_registro="2025-06-01", denominacao_social="Novo"),
                             _classe(denominacao_social="Velho")])
    assert list(s["nome"]) == ["Novo"]


@pytest.mark.parametrize("nome, classe, esperado, origem", [
    ("Alfa RF Referenciado DI", "Renda Fixa", "di", "denominacao"),
    ("Alfa Renda Fixa Referenciada DI", "Renda Fixa", "di", "denominacao"),
    ("Alfa DI Renda Fixa Referenciado", "Renda Fixa", "di", "denominacao"),
    ("Alfa Ref. DI LP", "Renda Fixa", "di", "denominacao"),
    ("Alfa Referenciado DI Crédito Privado", "Renda Fixa", "renda_fixa", "cadastro_cvm"),
    ("Alfa Referenciado DI Créd. Priv.", "Renda Fixa", "renda_fixa", "cadastro_cvm"),
    ("Alfa DI Renda Fixa Simples", "Renda Fixa", "renda_fixa", "cadastro_cvm"),
    ("Alfa Diferenciado Renda Fixa", "Renda Fixa", "renda_fixa", "cadastro_cvm"),
    ("Alfa Referenciado DI", "Multimercado", "multimercado", "cadastro_cvm"),
])
def test_classe_di_pela_denominacao(nome, classe, esperado, origem, parametros):
    s = _silver(parametros, [_classe(denominacao_social=nome, classificacao=classe)])
    assert (s.loc[0, "classe_fundo"], s.loc[0, "classe_fundo_origem"]) == (esperado, origem)


def test_padrao_de_di_e_parametro(parametros):
    nome = [_classe(denominacao_social="Alfa Renda Fixa Simples")]
    assert _silver(parametros, nome).loc[0, "classe_fundo"] == "renda_fixa"
    assert _silver({**parametros, "padrao_nome_fundo_di": r"\bSIMPLES\b"}, nome).loc[0, "classe_fundo"] == "di"
    with pytest.raises(FormatoInesperado, match="expressão regular inválida"):
        _silver({**parametros, "padrao_nome_fundo_di": "("}, nome)


@pytest.mark.parametrize("conversao, pagamento, carencia, esperado", [
    ("0", "0", "", 0), ("0", "1", "", 1), ("30", "31", "", 31),
    ("30", "0", "", 30), ("30", "1", "", 31),  # pagamento menor que a conversão: prazo contado depois dela
    ("0", "0", "90", 90), ("", "0", "", None), ("0", "", "", None),
])
def test_liquidez(conversao, pagamento, carencia, esperado):
    liq = F.liquidez(pd.DataFrame([_extrato(qt_dia_conversao_cota=conversao, qt_dia_pagto_resgate=pagamento,
                                            qt_dia_resgate_cotas=carencia)]))
    assert liq.loc[0, "liquidez_dias"] == esperado
    assert liq.loc[0, "data_extrato"] == date(2025, 3, 1)


def test_extrato_antigo_e_usado_com_a_data(parametros):
    s = _silver(parametros, [_classe()], extratos=[_extrato(dt_comptc="2016-02-01"), _extrato(dt_comptc="2015-01-01", qt_dia_pagto_resgate="9")])
    assert (s.loc[0, "liquidez_dias"], s.loc[0, "data_extrato"]) == (0, date(2016, 2, 1))


def test_fundo_sem_extrato_ou_fechado_fica_sem_liquidez(parametros):
    assert _silver(parametros, [_classe()]).loc[0, "liquidez_dias"] is None
    assert _silver(parametros, [_classe(forma_condominio="Fechado")], extratos=[_extrato()]).loc[0, "liquidez_dias"] is None


def test_cadastro_fic_constituicao_e_gestor_pessoa_fisica(parametros):
    s = _silver(parametros, [_classe(classe_cotas="S")],
                fundos=[_fundo(tipo_pessoa_gestor="PF", cpf_cnpj_gestor="00000000191")])
    assert s.loc[0, "eh_fic"] is True or s.loc[0, "eh_fic"] == True  # noqa: E712
    assert s.loc[0, "data_constituicao"] == date(2010, 5, 1)  # a da classe foi reiniciada pela RCVM 175
    assert s.loc[0, "cnpj_gestor"] is None and s.loc[0, "cnpj_administrador"] == "00000000000091"


# ---------------------------------------------------------------- informe e rentabilidade

def _informe(**kw) -> dict:
    base = {"tp_fundo_classe": "CLASSES - FIF", "cnpj_fundo_classe": "00.000.000/0000-01", "id_subclasse": "",
            "dt_comptc": "2025-06-02", "vl_quota": "1.5", "vl_patrim_liq": "100.00", "nr_cotst": "3"}
    return {**base, **kw}


def test_silver_informe_prefere_a_classe_na_migracao():
    df = F.silver_informe(pd.DataFrame([_informe(tp_fundo_classe="FI", nr_cotst="4"), _informe(),
                                        _informe(tp_fundo_classe="FI", dt_comptc="2025-06-01")]))
    assert list(df["data"]) == [date(2025, 6, 1), date(2025, 6, 2)]
    assert df["cotistas"].iloc[1] == 3


def test_repeticao_no_mesmo_tipo_da_falha():
    df = F.silver_informe(pd.DataFrame([_informe(), _informe(vl_quota="1.6")]))
    linhas = dq.checar_informe({"202506": dq.estatisticas_informe(df)}, date(2025, 6, 3))
    assert [x["checagem"] for x in dq.falhas(linhas)] == ["duplicidade_chave_fundo_id_data"]


def test_cota_zerada_e_aviso():
    df = F.silver_informe(pd.DataFrame([_informe(vl_quota="0.000")]))
    linhas = {x["checagem"]: x["resultado"] for x in dq.checar_informe({"202506": dq.estatisticas_informe(df)}, date(2025, 6, 3))}
    assert linhas["cota_zerada_ou_negativa"] == dq.AVISO and dq.FALHA not in linhas.values()


def test_numero_ilegivel_no_informe_falha():
    with pytest.raises(FormatoInesperado, match="número fora do formato"):
        F.silver_informe(pd.DataFrame([_informe(vl_quota="1,5")]))


FIM = date(2026, 12, 10)


def _serie(dias: int, taxa: float, fim: date = FIM) -> pd.DataFrame:
    datas = [fim - timedelta(days=i) for i in range(dias, -1, -1)]
    return pd.DataFrame({"data": datas, "v": [(1 + taxa) ** i for i in range(len(datas))]})


def _rentab(serie: pd.DataFrame, data_max: date = FIM, cdi_fim: date = FIM) -> pd.DataFrame:
    cdi = _serie(1300, 0.0004, cdi_fim).rename(columns={"v": "indice_acumulado"})
    cotas = serie.rename(columns={"v": "cota"}).assign(fundo_id="A")[["fundo_id", "data", "cota"]]
    return F.rentabilidade_fundos(["A"], cotas, cdi, data_max).set_index("janela_meses")


def test_pct_do_cdi_usa_as_mesmas_datas_mesmo_com_cdi_atrasado():
    """Fundo que rende exatamente o CDI dá 100%, ainda que o CDI publicado pare dois dias antes."""
    r = _rentab(_serie(1200, 0.0004), cdi_fim=FIM - timedelta(days=2))
    assert r["pct_benchmark"].tolist() == pytest.approx([1.0, 1.0, 1.0])
    assert r.loc[12, "data_ref"] == FIM - timedelta(days=2)


def test_rentabilidade_acima_do_cdi():
    r = _rentab(_serie(1200, 0.0005))
    assert r.loc[12, "rentabilidade"] == pytest.approx(1.0005 ** 365 - 1)
    assert r.loc[12, "pct_benchmark"] > 1


def _com_salto(fator: float) -> pd.DataFrame:
    s = _serie(1200, 0.0004)
    s.loc[s["data"] >= FIM - timedelta(days=100), "v"] *= fator
    return s


@pytest.mark.parametrize("serie, data_max, motivo", [
    (_serie(200, 0.0004), FIM, "historico_insuficiente"),
    (_serie(1200, 0.0004, FIM - timedelta(days=30)), FIM, "cota_desatualizada"),
    (_com_salto(0.1), FIM, "salto_de_cota"),
    (_serie(0, 0)[0:0], FIM, "sem_cotas"),
    (pd.concat([_serie(1200, 0.0004).iloc[:700], _serie(200, 0.0004)]), FIM, "buraco_no_inicio_da_janela"),
])
def test_rentabilidade_nula_tem_motivo(serie, data_max, motivo):
    r = _rentab(serie, data_max)
    assert r.loc[12, "motivo_nulo"] == motivo and pd.isna(r.loc[12, "rentabilidade"])
    assert dq.falhas(dq.checar_rentabilidade(r.reset_index(), ["fundo_id", "janela_meses"], "t")) == []


def test_queda_forte_de_mercado_nao_e_tratada_como_erro_de_cota():
    """26/10/2026: a bolsa caiu 14% e fundos de ações caíram mais de 30% no dia. É rentabilidade de verdade."""
    assert pd.isna(_rentab(_com_salto(0.6)).loc[12, "motivo_nulo"])


def test_gold_tem_o_esquema_e_as_caracteristicas_do_motor(parametros):
    s = _silver(parametros, [_classe()], extratos=[_extrato()])
    s["fundo_id"] = "A"
    resumo = pd.DataFrame([{"fundo_id": "A", "primeira_data": date(2023, 11, 1), "data_ref": FIM, "cota": 1.0,
                            "patrimonio": 1.0, "cotistas": 2.0}])
    rent = _rentab(_serie(1200, 0.0004)).reset_index()
    emissores = pd.DataFrame({"cnpj_raiz": ["00000000"], "emissor_segmento": ["S1"]})
    g = F.gold_fundos(s, resumo, rent, FIM, emissores)
    assert (g.loc[0, "classe"], g.loc[0, "historico_anos"]) == ("fundo", 16.6)
    assert g.loc[0, "rentab_vs_cdi_12m"] == pytest.approx(1.0)
    assert (g.loc[0, "emissor_segmento"], g.loc[0, "gestor_segmento"]) == ("S1", "S1")
    assert dq.falhas(dq.checar_fundos_gold(g, rent)) == []


@pytest.mark.parametrize("tabela, colunas", [
    ("gold.fundos", F.COLUNAS_GOLD_FUNDOS),
    ("bronze.cvm_informe_diario", ["mes", *(c.lower() for c in F.COLUNAS_INFORME), "fonte_url", "ingerido_em"]),
    ("bronze.cvm_registro_classe", [*(c.lower() for c in F.COLUNAS_CLASSE), "fonte_url", "ingerido_em"]),
    ("silver.fundos_informe", list(F.silver_informe(pd.DataFrame([_informe()])).columns)),
    ("gold.fundos_rentabilidade", list(_rentab(_serie(400, 0.0004)).reset_index()[
        ["fundo_id", "janela_meses", "data_ref", "data_inicio", "rentabilidade", "benchmark",
         "rentabilidade_benchmark", "pct_benchmark", "motivo_nulo"]].columns)),
])
def test_colunas_batem_com_o_esquema(tabela, colunas):
    from etl.lib.esquemas import ESQUEMAS
    assert [c.strip().split(" ")[0] for c in ESQUEMAS[tabela][0].split(",")] == colunas


def test_silver_cadastro_bate_com_o_esquema(parametros):
    from etl.lib.esquemas import ESQUEMAS
    esquema = [c.strip().split(" ")[0] for c in ESQUEMAS["silver.fundos_cadastro"][0].split(",")]
    assert list(_silver(parametros, [_classe()]).columns) == esquema


def test_seed_de_termos_carrega_e_recusa_termo_nao_normalizado():
    assert len(F.ler_ref_termos(SEEDS / "ref_termos_busca.csv")) > 0
    with pytest.raises(FormatoInesperado):
        F.ler_ref_termos(io.StringIO("termo,expansao\ncréd,CREDITO\n"))
