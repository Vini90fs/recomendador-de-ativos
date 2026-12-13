"""Preços e proventos do Yahoo Finance (chart v8). Não é API oficial: pausa entre as chamadas, poucas
tentativas curtas e parada cedo quando a fonte não responde. Decisões em docs/decisoes.md, D40 e D41.

Um símbolo que falha não derruba a carga: fica registrado com o motivo. O conjunto é conferido por exigir_cobertura."""
from __future__ import annotations

import json
import math
import time
from datetime import date, datetime, timedelta, timezone

import pandas as pd
import requests

from etl.lib.fontes import HEADERS, FonteIndisponivel
from etl.lib.transforma import FormatoInesperado

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{simbolo}"
SUFIXO_B3 = ".SA"
MESES = 37  # 36 da maior janela e 1 de folga para achar o ponto de partida
MOEDA = "BRL"

PAUSA_S = 0.3
ESPERAS_S = (2, 5, 10)  # antes da 2ª, 3ª e 4ª tentativas; só em erro de rede, HTTP 429 ou 5xx
TIMEOUT_S = 30
MAX_FALHAS_SEGUIDAS = 5  # fonte fora do ar ou bloqueando: não insiste nos outros símbolos
# Limites de qualidade da carga, não regras da filosofia.
MAX_FRACAO_FALHA = 0.05
MAX_FRACAO_SEM_PRECO = 0.40

OK, NAO_ENCONTRADO, SEM_PREGAO, FALHA = "ok", "nao_encontrado", "sem_pregao", "falha"


def _epoch(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())


def parametros(hoje: date) -> dict:
    """Do primeiro dia da janela até ontem: o pregão de hoje pode estar aberto."""
    inicio = (pd.Timestamp(hoje) - pd.DateOffset(months=MESES)).date()
    return {"period1": _epoch(inicio), "period2": _epoch(hoje), "interval": "1d", "events": "div,split"}


def _numero(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def interpretar(conteudo: bytes, simbolo: str) -> dict:
    """Corpo do chart -> {precos: [(data, fechamento, ajustado, volume)], proventos: [(data, valor)], desdobramentos}."""
    try:
        r = json.loads(conteudo)["chart"]["result"][0]
        meta = r["meta"]
        if meta["symbol"].upper() != simbolo.upper() or meta["currency"] != MOEDA:
            raise FormatoInesperado(f"{simbolo}: devolveu {meta['symbol']} em {meta['currency']}")
        fuso = timedelta(seconds=int(meta["gmtoffset"]))

        def dia(ts) -> date:
            return (datetime.fromtimestamp(int(ts), timezone.utc) + fuso).date()

        precos = {}
        if r.get("timestamp"):
            cotacao, ajuste = r["indicators"]["quote"][0], r["indicators"]["adjclose"][0]["adjclose"]
            for ts, c, a, v in zip(r["timestamp"], cotacao["close"], ajuste, cotacao["volume"], strict=True):
                c, a = _numero(c), _numero(a)
                if c and a and c > 0 and a > 0:  # dia sem negócio vem nulo
                    precos[dia(ts)] = (c, a, _numero(v))
        eventos = r.get("events") or {}
        proventos = [(dia(e["date"]), float(e["amount"])) for e in (eventos.get("dividends") or {}).values()]
        desdobramentos = [(dia(e["date"]), float(e["numerator"]) / float(e["denominator"]))
                          for e in (eventos.get("splits") or {}).values()]
    except FormatoInesperado:
        raise
    except (ValueError, KeyError, TypeError, IndexError, AttributeError, ZeroDivisionError) as e:
        raise FormatoInesperado(f"{simbolo}: resposta do Yahoo fora do formato ({type(e).__name__}: {e})") from e
    return {"precos": [(d, *v) for d, v in sorted(precos.items())], "proventos": sorted(proventos),
            "desdobramentos": sorted(desdobramentos)}


def consultar(simbolo: str, hoje: date, get=requests.get, dormir=time.sleep) -> dict:
    """{simbolo, resultado, motivo, precos, proventos, desdobramentos}. Nunca levanta: a falha vira motivo."""
    vazio = {"simbolo": simbolo, "precos": [], "proventos": [], "desdobramentos": []}
    motivo = ""
    for espera in (0, *ESPERAS_S):
        if espera:
            dormir(espera)
        try:
            r = get(URL.format(simbolo=simbolo), params=parametros(hoje), headers=HEADERS, timeout=TIMEOUT_S)
        except requests.RequestException as e:
            motivo = f"{type(e).__name__}: {str(e)[:200]}"
            continue
        if r.status_code == 404:
            return {**vazio, "resultado": NAO_ENCONTRADO, "motivo": "o Yahoo não conhece o símbolo (HTTP 404)"}
        if r.status_code == 200:
            try:
                d = interpretar(r.content, simbolo)
            except FormatoInesperado as e:
                return {**vazio, "resultado": FALHA, "motivo": str(e)[:300]}
            if not d["precos"]:
                return {**vazio, "resultado": SEM_PREGAO, "motivo": "nenhum pregão com preço na janela"}
            return {"simbolo": simbolo, "resultado": OK, "motivo": None, **d}
        motivo = f"HTTP {r.status_code}: {r.text[:120]}"
        if r.status_code != 429 and r.status_code < 500:
            break
    return {**vazio, "resultado": FALHA, "motivo": motivo}


def consultar_todos(simbolos: list[str], hoje: date, get=requests.get, dormir=time.sleep) -> list[dict]:
    """Um símbolo por vez, uma passada só. MAX_FALHAS_SEGUIDAS levanta FonteIndisponivel."""
    saida, seguidas = [], 0
    for i, s in enumerate(simbolos):
        if i:
            dormir(PAUSA_S)
        saida.append(consultar(s, hoje, get, dormir))
        seguidas = seguidas + 1 if saida[-1]["resultado"] == FALHA else 0
        if seguidas == MAX_FALHAS_SEGUIDAS:
            raise FonteIndisponivel(f"Yahoo: {seguidas} falhas seguidas, parei em {i + 1} de {len(simbolos)}; "
                                    f"última: {saida[-1]['motivo']}")
    return saida


def exigir_cobertura(resultados: list[dict]) -> None:
    """Levanta se a carga como um todo não presta. Símbolo desconhecido é esperado; falha de acesso, não."""
    n = len(resultados)
    falha = [r for r in resultados if r["resultado"] == FALHA]
    sem = sum(r["resultado"] != OK for r in resultados)
    if not n or len(falha) / n > MAX_FRACAO_FALHA:
        raise FonteIndisponivel(f"Yahoo: {len(falha)} de {n} símbolos falharam (limite {MAX_FRACAO_FALHA:.0%}); "
                                f"exemplo: {falha[0]['motivo'] if falha else 'nenhum símbolo pedido'}")
    if sem / n > MAX_FRACAO_SEM_PRECO:
        raise FonteIndisponivel(f"Yahoo: {sem} de {n} símbolos sem preço (limite {MAX_FRACAO_SEM_PRECO:.0%})")
