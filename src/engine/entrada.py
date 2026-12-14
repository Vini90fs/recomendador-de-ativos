"""Saneamento das características recebidas: dado do usuário nunca derruba o motor.

Cada campo do contrato (seção 5 do CLAUDE.md) tem um tipo esperado. Número escrito
como texto ("2029", "0.9", "1,1") é convertido. Valor do tipo errado ou ilegível
(texto que não é número, como "vinte e nove", NaN, booleano em campo numérico) vira
ausente (None) e o nome do campo é devolvido em `ignorados`, para a tela poder dizer
o que não foi entendido. Aqui só há tipos do contrato, nenhum limite de negócio.
"""
from __future__ import annotations

import math

CAMPOS_TEXTO = ("classe", "tipo", "emissor", "emissor_segmento", "gestor_segmento", "indexador", "setor", "tipo_fii",
                "classe_fundo", "publico_alvo", "fonte_dados", "perfil_investidor")
CAMPOS_REAIS = ("taxa", "percentual_cdi", "rentab_vs_cdi_12m", "historico_anos", "pct_cotas_fii")
CAMPOS_INTEIROS = ("vencimento_ano", "liquidez_dias", "n_imoveis", "n_inquilinos", "n_regioes", "fiis_na_carteira",
                   "prazo_objetivo_anos")
CAMPOS_BOOLEANOS = ("isento_ir", "eh_fic", "eh_credito_privado", "vencido")


def _texto_para_numero(v: str):
    """Número escrito como texto ("2029", "0.9", "1,1") -> float; senão None."""
    s = v.strip()
    if "," in s and "." not in s:
        s = s.replace(",", ".")  # vírgula decimal
    try:
        return float(s)
    except ValueError:
        return None


def _real(v):
    if isinstance(v, str):
        v = _texto_para_numero(v)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v) if math.isfinite(v) else None


def _inteiro(v):
    r = _real(v)
    return int(r) if r is not None and r.is_integer() else None


def _texto(v):
    return v if isinstance(v, str) and v.strip() else None


def _booleano(v):
    return v if isinstance(v, bool) else None


_CONVERSORES = {**{c: _texto for c in CAMPOS_TEXTO}, **{c: _real for c in CAMPOS_REAIS},
                **{c: _inteiro for c in CAMPOS_INTEIROS}, **{c: _booleano for c in CAMPOS_BOOLEANOS}}


def sanear(caracteristicas: dict | None) -> tuple[dict, list[str]]:
    """Devolve (características saneadas, campos ignorados por tipo errado ou ilegível).

    Campos fora do contrato passam sem mudança; os do contrato que faltam viram None.
    """
    entrada = caracteristicas if isinstance(caracteristicas, dict) else {}
    saida, ignorados = {}, []
    for campo, valor in entrada.items():
        conversor = _CONVERSORES.get(campo)
        if conversor is None:
            saida[campo] = valor
            continue
        convertido = conversor(valor) if valor is not None else None
        if valor is not None and convertido is None:
            ignorados.append(campo)
        saida[campo] = convertido
    for campo in _CONVERSORES:
        saida.setdefault(campo, None)
    return saida, sorted(ignorados)
