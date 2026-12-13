"""Do texto ao veredito. Junta o parser, a base e o motor; o veredito sai só do motor."""
from __future__ import annotations

from datetime import date

from src.engine import SEM_REGRA, avaliar, carregar
from src.parser.identificar import IDENTIFICADO, NAO_IDENTIFICADO, identificar


def _mensagem(r: dict) -> str | None:
    """A frase honesta que abre a resposta quando algo não está na base."""
    if r["status"] == NAO_IDENTIFICADO:
        return f"Não identifiquei o ativo{' (' + r['nao_encontrado'] + ')' if r['nao_encontrado'] else ''}."
    if r["status"] != IDENTIFICADO or not r["nao_encontrado"]:
        return None
    inicio = f"Não encontrei dados de {r['nao_encontrado']} na base"
    if r["avaliacao"]["veredito"] == SEM_REGRA:
        return f"{inicio}, e o que foi informado não basta para aplicar uma regra."
    return f"{inicio}; pelas características informadas, a regra diz:"


def analisar(texto, base, hoje: date, escolha: dict | None = None, prazo_objetivo_anos: int | None = None,
             perfil_investidor: str | None = None) -> dict:
    """Resultado de identificar() mais `avaliacao` (saída do motor) e `mensagem`.

    Só há avaliação com o ativo identificado: enquanto o usuário não escolhe, ou se nada foi entendido, é None.
    O que for preenchido na tela (prazo e perfil) vence o que está no texto. Falha de consulta à base propaga:
    nunca pode virar "não encontrei"."""
    r = identificar(texto, base, hoje, escolha)
    r["avaliacao"] = None
    for campo, valor in (("prazo_objetivo_anos", prazo_objetivo_anos), ("perfil_investidor", perfil_investidor)):
        if valor is not None:
            r["caracteristicas"][campo] = valor
    if r["status"] == IDENTIFICADO:
        regras, parametros = carregar(base.regras(), base.parametros())
        # Na entrada, 0 é o sinal de "reserva de emergência"; o valor que as regras comparam é dado.
        if r["caracteristicas"].get("prazo_objetivo_anos") == 0:
            r["caracteristicas"]["prazo_objetivo_anos"] = parametros.get("prazo_reserva_anos", 0)
        r["avaliacao"] = avaliar(r["caracteristicas"], regras, parametros, hoje.year)
    r["mensagem"] = _mensagem(r)
    return r
