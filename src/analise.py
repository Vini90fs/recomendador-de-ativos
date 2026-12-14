"""Do texto ao veredito. Junta o parser, a base e o motor; o veredito sai só do motor."""
from __future__ import annotations

import re
from datetime import date

from src.engine import SEM_REGRA, ConfiguracaoInvalida, avaliar, carregar
from src.parser.identificar import IDENTIFICADO, NAO_IDENTIFICADO, identificar
from src.texto import normalizar

PADRAO_CREDITO_PRIVADO = "padrao_nome_fundo_credito_privado"


def _eh_credito_privado(r: dict, parametros: dict) -> bool:
    """True se a denominação do fundo na base (ou, sem fundo na base, o texto digitado) informa crédito privado.

    O termo descreve o tipo do fundo, como na D23; não identifica nenhum. Sem o parâmetro na tabela, nada
    corresponde: o código pode ir ao ar antes dos dados (D53)."""
    padrao = parametros.get(PADRAO_CREDITO_PRIVADO)
    if not padrao:
        return False
    nome = (r["dados"] or {}).get("nome") or r["texto"]
    try:
        return re.search(padrao, normalizar(nome)) is not None
    except re.error as e:
        raise ConfiguracaoInvalida([f"parâmetro {PADRAO_CREDITO_PRIVADO}: expressão regular inválida ({e})"]) from e


def _mensagem(r: dict) -> str | None:
    """A frase honesta que abre a resposta quando algo não está na base."""
    if r["status"] == NAO_IDENTIFICADO:
        return f"Não identifiquei o ativo{' (' + r['nao_encontrado'] + ')' if r['nao_encontrado'] else ''}."
    if r["status"] != IDENTIFICADO or not r["nao_encontrado"]:
        return None
    inicio = f"Não encontrei dados de {r['nao_encontrado']} na base"
    if r["avaliacao"]["veredito"] == SEM_REGRA:
        return f"{inicio}, e a filosofia não tem regra para o que foi informado. Isso não é aprovação nem reprovação."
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
        if r["caracteristicas"].get("classe") == "fundo":
            r["caracteristicas"]["eh_credito_privado"] = _eh_credito_privado(r, parametros)
        r["avaliacao"] = avaliar(r["caracteristicas"], regras, parametros, hoje.year)
    r["mensagem"] = _mensagem(r)
    return r
