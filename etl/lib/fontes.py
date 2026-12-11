"""Download das fontes públicas. Qualquer falha levanta FonteIndisponivel (regra 7 do CLAUDE.md):
o notebook não captura e o Job termina em erro. Nenhuma tabela fica pela metade; se uma etapa
falha, as anteriores já foram regravadas e as seguintes não rodam."""
from __future__ import annotations

import time

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; recomendador-etl/1.0)"}
TIMEOUT_S = 120
TENTATIVAS = 2
ESPERA_ENTRE_TENTATIVAS_S = 10


class FonteIndisponivel(RuntimeError):
    """Rede falhou, HTTP diferente de 200 ou resposta vazia."""


def baixar(url: str, params: dict | None = None) -> bytes:
    """GET com uma nova tentativa só para erro de rede ou HTTP 5xx. Devolve o corpo (bytes)."""
    ultimo_erro = ""
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=TIMEOUT_S)
        except requests.RequestException as e:
            ultimo_erro = f"{type(e).__name__}: {e}"
        else:
            if r.status_code == 200:
                if not r.content.strip():
                    raise FonteIndisponivel(f"resposta vazia de {r.url}")
                return r.content
            ultimo_erro = f"HTTP {r.status_code} em {r.url}: {r.text[:300]}"
            if r.status_code < 500:
                break  # 4xx não melhora tentando de novo
        if tentativa < TENTATIVAS:
            time.sleep(ESPERA_ENTRE_TENTATIVAS_S)
    raise FonteIndisponivel(ultimo_erro)
