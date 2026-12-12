"""Download das fontes públicas. Qualquer falha levanta FonteIndisponivel (regra 7 do CLAUDE.md):
o notebook não captura e o Job termina em erro. Nenhuma tabela fica pela metade; se uma etapa
falha, as anteriores já foram regravadas e as seguintes não rodam."""
from __future__ import annotations

import time

import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; recomendador-etl/1.0)"}
TIMEOUT_S = 120
# Espera antes da 2ª, 3ª, 4ª e 5ª tentativas (decisoes.md D20).
ESPERAS_S = (10, 20, 40, 80)
TENTATIVAS = len(ESPERAS_S) + 1
# Teto por chamada de baixar (requisições + esperas): nenhuma tentativa nova começa depois dele.
# O timeout do requests conta inatividade: um download grande que segue chegando não é cortado.
PRAZO_TOTAL_S = 300


class FonteIndisponivel(RuntimeError):
    """Rede falhou, HTTP diferente de 200, resposta vazia ou página de erro no lugar do dado."""


def _pagina_de_erro(conteudo: bytes) -> bool:
    """Corpo que começa com "<" (HTML, XHTML ou XML), ignorando BOM e espaços. Nenhuma fonte do projeto
    publica esses formatos: com status 200, é página de erro do servidor."""
    return conteudo.lstrip(b"\xef\xbb\xbf \t\r\n").startswith(b"<")


def baixar(url: str, params: dict | None = None) -> bytes:
    """GET que devolve o corpo (bytes). Tenta de novo, com espera crescente, em erro de rede, HTTP 5xx
    ou página de erro com status 200; para em TENTATIVAS ou PRAZO_TOTAL_S e levanta FonteIndisponivel."""
    ultimo_erro = ""
    inicio = time.monotonic()
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            r = requests.get(url, params=params, headers=HEADERS,
                             timeout=min(TIMEOUT_S, max(1, PRAZO_TOTAL_S - (time.monotonic() - inicio))))
        except requests.RequestException as e:
            ultimo_erro = f"{type(e).__name__}: {e}"
        else:
            if r.status_code == 200:
                if not r.content.strip():
                    raise FonteIndisponivel(f"resposta vazia de {r.url}")
                if not _pagina_de_erro(r.content):
                    return r.content
                ultimo_erro = f"HTTP 200 com página de erro em {r.url}: {r.text[:300]}"
            else:
                ultimo_erro = f"HTTP {r.status_code} em {r.url}: {r.text[:300]}"
                if r.status_code < 500:
                    break  # 4xx não melhora tentando de novo
        if tentativa == TENTATIVAS:
            break
        espera = ESPERAS_S[tentativa - 1]
        if time.monotonic() - inicio + espera >= PRAZO_TOTAL_S:
            break
        print(f"tentativa {tentativa} de {TENTATIVAS} falhou, nova em {espera} s: {ultimo_erro[:120]}", flush=True)
        time.sleep(espera)
    raise FonteIndisponivel(f"{tentativa} tentativa(s) em {time.monotonic() - inicio:.0f} s; última: {ultimo_erro}")
