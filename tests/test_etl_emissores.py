"""Emissores (BCB): trimestre publicado, formato da API, segmento, apelidos. Sem rede."""
import io
import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from etl.lib import dq
from etl.lib import emissores as E
from etl.lib.esquemas import ESQUEMAS
from etl.lib.fontes import FonteIndisponivel
from etl.lib.transforma import FormatoInesperado

SEEDS = Path(__file__).resolve().parents[1] / "etl" / "seeds"
VAZIO = b'{"@odata.context": "x", "value": []}'


def _inst(**kw) -> dict:
    return {"CodInst": "00000001", "Data": "202609", "NomeInstituicao": "Banco  Exemplo S.A.",
            "SegmentoTb": "Banco Múltiplo", "Sr": "S1", "CodConglomeradoPrudencial": "C1", "Situacao": "A",
            "Uf": "SP", **kw}


def _json(*linhas) -> bytes:
    return json.dumps({"value": list(linhas)}).encode()


def _silver(*linhas) -> pd.DataFrame:
    return E.silver_emissores(E.ler_cadastro(_json(*linhas)))


def _colunas(tabela: str) -> list[str]:
    return [c.strip().split(" ")[0] for c in ESQUEMAS[tabela][0].split(",")]


@pytest.mark.parametrize("hoje, esperado", [
    (date(2026, 12, 12), ["202609", "202606", "202603"]),
    (date(2026, 1, 5), ["202512", "202509", "202506"]),
    (date(2026, 4, 1), ["202603", "202512", "202509"]),
])
def test_trimestres_encerrados_do_mais_novo_para_o_mais_antigo(hoje, esperado):
    assert E.trimestres(hoje, 3) == esperado


def test_recua_ate_o_trimestre_publicado():
    """A API responde 200 com lista vazia para trimestre ainda não publicado."""
    df, url = E.baixar_cadastro(lambda u: _json(_inst(Data="202606")) if "202606" in u else VAZIO, date(2026, 12, 12))
    assert len(df) == 1 and "@AnoMes=202606" in url


def test_nenhum_trimestre_publicado_falha():
    with pytest.raises(FonteIndisponivel):
        E.baixar_cadastro(lambda u: VAZIO, date(2026, 12, 12))


def test_erro_da_fonte_nao_e_engolido():
    def fora_do_ar(url):
        raise FonteIndisponivel("HTTP 500")
    with pytest.raises(FonteIndisponivel):
        E.baixar_cadastro(fora_do_ar, date(2026, 12, 12))


@pytest.mark.parametrize("conteudo", [b"nao e json", b"[]", b'{"erro": 1}', b'{"value": 3}', b'{"value": [{"CodInst": "1"}]}'])
def test_formato_inesperado_da_api_falha(conteudo):
    with pytest.raises(FormatoInesperado):
        E.ler_cadastro(conteudo)


def test_silver_so_ativas_com_nome_normalizado():
    s = _silver(_inst(), _inst(CodInst="00000002", Situacao="I"), _inst(CodInst="00000003", Sr=None))
    assert s["cnpj_raiz"].tolist() == ["00000001", "00000003"]
    assert s.loc[0, "nome"] == "Banco Exemplo S.A." and s.loc[0, "nome_busca"] == "BANCO EXEMPLO S A"
    assert s["emissor_segmento"].tolist() == ["S1", None]


@pytest.mark.parametrize("campo, valor", [("Sr", "S6"), ("CodInst", "123"), ("Situacao", "Z")])
def test_valor_fora_do_esperado_falha(campo, valor):
    with pytest.raises(FormatoInesperado):
        _silver(_inst(**{campo: valor}))


def test_segmento_pelo_cnpj_da_instituicao():
    s = _silver(_inst(), _inst(CodInst="00000003", Sr=None))
    cnpjs = pd.Series(["00000001000199", "00000003000100", "00000009000100", None], dtype=object)
    assert E.segmento_por_cnpj(cnpjs, s).tolist() == ["S1", None, None, None]


def _ref(texto: str) -> pd.DataFrame:
    return E.ler_aliases(io.StringIO(texto))


def test_ref_emissores_junta_apelidos_e_bate_com_o_esquema():
    s = _silver(_inst(), _inst(CodInst="00000002", Sr="S4"))
    g = E.gold_ref_emissores(s, _ref("# fonte\nalias,cnpj_raiz\nEXEMPLO,00000001\nBANCO EX,00000001\n"))
    assert g["aliases"].tolist() == ["BANCO EX|EXEMPLO", None]
    assert list(g.columns) == _colunas("gold.ref_emissores")
    assert list(s.columns) == _colunas("silver.emissores")
    assert [*E.COLUNAS.values(), "fonte_url", "ingerido_em"] == _colunas("bronze.bcb_instituicoes")


def test_apelido_para_cnpj_fora_do_cadastro_e_falha():
    aliases = _ref("alias,cnpj_raiz\nEXEMPLO,00000009\n")
    falhas = dq.falhas(dq.checar_ref_emissores(E.gold_ref_emissores(_silver(_inst()), aliases), aliases))
    assert [f["checagem"] for f in falhas] == ["apelido_fora_do_cadastro"]


@pytest.mark.parametrize("texto", [
    "alias,cnpj_raiz,segmento\nEXEMPLO,00000001,S1\n",
    "alias,cnpj_raiz\nexemplo,00000001\n",
    "alias,cnpj_raiz\nEXEMPLO,00000001\nEXEMPLO,00000002\n",
    "alias,cnpj_raiz\nEXEMPLO,1\n",
])
def test_seed_de_apelidos_mal_formado_falha(texto):
    with pytest.raises(FormatoInesperado):
        _ref(texto)


def test_seed_real_de_apelidos_carrega():
    assert len(E.ler_aliases(SEEDS / "ref_emissores_aliases.csv")) > 0


def test_checagens_do_cadastro():
    todos = [_inst(CodInst=f"0000000{i}", Sr=f"S{i}") for i in range(1, 6)]
    assert dq.falhas(dq.checar_emissores(_silver(*todos), date(2026, 12, 12))) == []
    sem_s1 = dq.falhas(dq.checar_emissores(_silver(*todos[1:]), date(2026, 12, 12)))
    assert [f["checagem"] for f in sem_s1] == ["instituicoes_S1"]
    velho = {x["checagem"]: x["resultado"] for x in dq.checar_emissores(_silver(*todos), date(2027, 12, 12))}
    assert velho["atualizacao"] == "AVISO"
