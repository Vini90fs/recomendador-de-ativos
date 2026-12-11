"""Motor de regras puro (sem I/O). Ver seção 5 do CLAUDE.md."""
from .avaliador import SEM_REGRA, RegraInvalida, avaliar, avaliar_condicao, regras_disparadas
from .carga import parametros_de_linhas, regras_de_linhas, validar
from .derivados import derivar
from .ir import aliquota_ir, equivalente_bruto

__all__ = ["SEM_REGRA", "RegraInvalida", "avaliar", "avaliar_condicao", "regras_disparadas",
           "parametros_de_linhas", "regras_de_linhas", "validar", "derivar",
           "aliquota_ir", "equivalente_bruto"]
