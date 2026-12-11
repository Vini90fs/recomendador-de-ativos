"""Motor de regras puro (sem I/O). Ver seção 5 do CLAUDE.md."""
from .avaliador import SEM_REGRA, RegraInvalida, avaliar, avaliar_condicao, regras_disparadas
from .carga import ConfiguracaoInvalida, carregar, parametros_de_linhas, regras_de_linhas, validar
from .derivados import derivar
from .entrada import sanear
from .ir import aliquota_ir, equivalente_bruto

__all__ = ["SEM_REGRA", "RegraInvalida", "ConfiguracaoInvalida", "avaliar", "avaliar_condicao",
           "regras_disparadas", "carregar", "parametros_de_linhas", "regras_de_linhas", "validar",
           "derivar", "sanear", "aliquota_ir", "equivalente_bruto"]
