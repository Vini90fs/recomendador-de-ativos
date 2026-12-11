"""Tabela regressiva de IR e equivalente bruto: entradas e saídas esperadas."""
import pytest

from src.engine import aliquota_ir, equivalente_bruto


@pytest.mark.parametrize("prazo_dias, aliquota", [
    (0, 0.225), (180, 0.225), (181, 0.20), (360, 0.20), (361, 0.175), (720, 0.175), (721, 0.15), (3650, 0.15),
    (None, None),
])
def test_aliquota_ir(prazo_dias, aliquota, parametros):
    assert aliquota_ir(prazo_dias, parametros["tabela_ir_regressiva"]) == aliquota


@pytest.mark.parametrize("taxa, prazo_dias, esperado", [
    (0.90, 800, 1.058824),   # LCI 90% CDI, mais de 2 anos -> 15%
    (0.90, 100, 1.161290),   # LCI 90% CDI, até 180 dias -> 22,5%
    (0.95, 365, 1.151515),   # LCA 95% CDI, 1 ano -> 17,5%
    (0.065, 1000, 0.076471), # taxa prefixada isenta 6,5% a.a., longo prazo
])
def test_equivalente_bruto(taxa, prazo_dias, esperado, parametros):
    assert equivalente_bruto(taxa, prazo_dias, parametros["tabela_ir_regressiva"]) == pytest.approx(esperado, abs=1e-6)


def test_equivalente_bruto_sem_prazo_usa_aliquota_padrao(parametros):
    assert equivalente_bruto(0.85, None, parametros["tabela_ir_regressiva"], aliquota_padrao=0.15) == pytest.approx(1.0)


def test_equivalente_bruto_sem_prazo_e_sem_padrao(parametros):
    assert equivalente_bruto(0.85, None, parametros["tabela_ir_regressiva"]) is None


def test_equivalente_bruto_sem_taxa(parametros):
    assert equivalente_bruto(None, 800, parametros["tabela_ir_regressiva"]) is None
