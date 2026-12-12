"""registrar_dq: grava gold.dq_checks ANTES de levantar erro (decisoes.md D18). Sessão Spark simulada,
que só anota a ordem dos comandos."""
import pandas as pd
import pytest

from etl.lib import dq
from etl.lib.spark_io import gravar, gravar_consulta, gravar_lotes, registrar_dq


class _Spark:
    def __init__(self):
        self.eventos = []

    def sql(self, comando):
        self.eventos.append(("sql", comando))

    def createDataFrame(self, linhas, esquema):
        return _Df(self, linhas)


class _Df:
    def __init__(self, spark, linhas):
        self.spark, self.linhas, self.modo, self.write = spark, linhas, None, self

    def mode(self, modo):
        self.modo = modo
        return self

    def option(self, *_):
        return self

    def saveAsTable(self, nome):
        self.spark.eventos.append((self.modo, nome, self.linhas))


def _comandos(spark):
    return [e[0] if e[0] != "sql" else e[1].split()[0] for e in spark.eventos]


def test_falha_e_registrada_antes_do_raise():
    spark = _Spark()
    with pytest.raises(dq.QualidadeReprovada, match="gold.benchmarks.linhas"):
        registrar_dq(spark, [dq.linha("gold.benchmarks", "linhas", dq.FALHA, "0 linhas", 0)])
    assert _comandos(spark) == ["CREATE", "DELETE", "append"]
    assert spark.eventos[-1][1] == "arko.gold.dq_checks"
    assert spark.eventos[-1][2][0][:3] == ("gold.benchmarks", "linhas", dq.FALHA)


def test_aviso_nao_bloqueia_e_so_apaga_as_tabelas_checadas():
    spark = _Spark()
    registrar_dq(spark, [dq.linha("silver.a", "x", dq.AVISO), dq.linha("gold.b", "y", dq.OK)])
    apaga = next(e[1] for e in spark.eventos if e[0] == "sql" and e[1].startswith("DELETE"))
    assert apaga == "DELETE FROM arko.gold.dq_checks WHERE tabela IN ('gold.b', 'silver.a')"


def test_sem_checagem_falha():
    with pytest.raises(ValueError):
        registrar_dq(_Spark(), [])


def test_gravar_sobrescreve_e_recusa_colunas_fora_do_esquema():
    spark = _Spark()
    df = pd.DataFrame({"chave": ["a"], "valor": ["1"], "tipo": ["int"], "descricao": [float("nan")]})
    gravar(spark, df, "gold.parametros")
    assert spark.eventos[0] == ("overwrite", "arko.gold.parametros", [("a", "1", "int", None)])
    with pytest.raises(ValueError, match="diferem do esquema"):
        gravar(spark, df.drop(columns="tipo"), "gold.parametros")


def _lote(n):
    return pd.DataFrame({"termo": [f"T{n}"], "expansao": [""]})


def _trocou(spark):
    return any(e[0] == "sql" and e[1].startswith("CREATE OR REPLACE") for e in spark.eventos)


def test_lotes_so_trocam_a_tabela_definitiva_no_fim():
    spark, ordem = _Spark(), []
    total = gravar_lotes(spark, (_lote(i) for i in range(3)), "gold.ref_termos_busca",
                         conferir=lambda: ordem.append(_trocou(spark)))
    assert total == 3 and ordem == [False]  # a conferência roda antes da troca
    assert _comandos(spark) == ["DROP", "append", "append", "append", "CREATE", "DROP", "COMMENT"]
    assert {e[1] for e in spark.eventos if e[0] == "append"} == {"arko.gold.ref_termos_busca__carga"}


def test_lote_ou_conferencia_que_falha_nao_toca_na_tabela_definitiva():
    def lotes():
        yield _lote(1)
        raise RuntimeError("fonte caiu")

    def reprova():
        raise dq.QualidadeReprovada("x")

    for args, erro in (((lotes(),), RuntimeError), (([_lote(1)],), dq.QualidadeReprovada), (([],), ValueError)):
        spark = _Spark()
        with pytest.raises(erro):
            gravar_lotes(spark, *args, "gold.ref_termos_busca", conferir=reprova)
        assert not _trocou(spark)


def test_gravar_consulta_usa_colunas_e_tipos_do_esquema():
    spark = _Spark()
    gravar_consulta(spark, "SELECT 1", "gold.ref_termos_busca")
    assert spark.eventos[0][1] == ("CREATE OR REPLACE TABLE arko.gold.ref_termos_busca AS SELECT CAST(termo AS STRING) "
                                   "AS termo, CAST(expansao AS STRING) AS expansao FROM (SELECT 1)")
