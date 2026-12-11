"""Detecta nomes de ativos e de instituições no código e nos seeds de regras.

Regra inviolável 1 do CLAUDE.md: o julgamento usa só características, nunca o nome
do ativo. Esta é a ÚNICA lista de nomes do repositório, e existe só para detectar
violações. Chamado por scripts/check_no_hardcode.sh. Sai com 1 se encontrar algo.

Alvos: src/, app/ e etl/ inteiros (exceto etl/seeds/) e os seeds etl/seeds/regras*.csv e
etl/seeds/parametros*.csv. Os seeds de referência (etl/seeds/ref_*.csv) ficam de fora de
propósito: eles contêm nomes de emissores e tickers por definição.
"""
from __future__ import annotations

import io
import re
import sys
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PASTAS_OBRIGATORIAS = ("src", "app", "etl")
# Pasta varrida só pelos SEEDS_GLOBS (os seeds de referência ficam de fora).
PASTAS_EXCLUIDAS = ("etl/seeds",)
SEEDS_GLOBS = ("etl/seeds/regras*.csv", "etl/seeds/parametros*.csv")
EXTENSOES = {".py", ".json", ".yaml", ".yml", ".csv"}

# Ticker em MAIÚSCULAS em qualquer lugar do arquivo: 4 letras + 1 ou 2 dígitos.
TICKER_MAIUSC = re.compile(r"\b[A-Z]{4}[0-9]{1,2}\b")
# Ticker em qualquer caixa, só dentro de texto (strings Python e valores de CSV/JSON),
# e só com os sufixos usados na B3 (ON/PN/PNA/PNB/units/BDRs). Evita casar nomes de
# variável como item1 ou dias30, e palavras técnicas como http2.
TICKER_QUALQUER = re.compile(r"\b[a-z]{4}(?:3|4|5|6|7|8|11|3[1-59])\b", re.IGNORECASE)
# Palavras técnicas com cara de ticker que nunca são ativo.
PERMITIDOS = {"http2", "http3", "html4", "html5", "uuid1", "uuid3", "uuid4", "uuid5",
              "base16", "base32", "base64", "base85", "utf8", "utf16", "utf32",
              "sha1", "sha256", "sha512", "ipv4", "ipv6"}
YAHOO = re.compile(r"""(["']\^[A-Z]{3,}[0-9]*["']|\b[A-Z]{4}[0-9]{1,2}\.SA\b)""", re.IGNORECASE)
TITULO_COM_ANO = re.compile(r"tesouro[^\"'\n,;]{0,25}\b(?:19|20)[0-9]{2}\b", re.IGNORECASE)
CNPJ = re.compile(r"\b[0-9]{2}\.[0-9]{3}\.[0-9]{3}/[0-9]{4}-[0-9]{2}\b|\b[0-9]{14}\b")
# Nomes de bancos, gestoras e corretoras. Nomes que também são palavras comuns
# (original, modal, pan, bv, c6, legacy, safra) só casam na forma composta.
INSTITUICOES = re.compile(
    r"\b(?:ita[uú]|bradesco|santander|nubank|btg|pactual|caixa econ[oô]mica|"
    r"banco do brasil|banco inter|inter&co|xp investimentos|\bxp\b|c6 bank|banco safra|"
    r"sicoob|sicredi|banrisul|daycoval|banco pan|banco original|banco modal|"
    r"mercado pago|picpay|agibank|bmg|abc brasil|votorantim|banco bv|rabobank|"
    r"citibank|j\.?\s?p\.?\s?morgan|credit suisse|\bubs\b|kinea|vinci partners|"
    r"verde asset|spx capital|legacy capital|kapitalo|ibiuna)\b",
    re.IGNORECASE,
)


def _trechos_de_texto(caminho: Path, conteudo: str) -> list[tuple[int, str]]:
    """Linhas (nº, texto) onde só há texto de dados: strings Python ou o arquivo todo."""
    if caminho.suffix != ".py":
        return list(enumerate(conteudo.splitlines(), start=1))
    trechos = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(conteudo).readline):
            if tok.type == tokenize.STRING:
                for i, linha in enumerate(tok.string.splitlines()):
                    trechos.append((tok.start[0] + i, linha))
    except (tokenize.TokenError, SyntaxError, IndentationError):
        # Arquivo que não tokeniza: varre tudo (mais estrito, nunca menos).
        return list(enumerate(conteudo.splitlines(), start=1))
    return trechos


def _tickers(regex: re.Pattern, linhas) -> list[tuple[int, str]]:
    achados = []
    for n, linha in linhas:
        for m in regex.finditer(linha):
            if m.group(0).lower() not in PERMITIDOS:
                achados.append((n, m.group(0)))
    return achados


def verificar_arquivo(caminho: Path) -> list[tuple[str, int, str]]:
    conteudo = caminho.read_text(encoding="utf-8", errors="replace")
    linhas = list(enumerate(conteudo.splitlines(), start=1))
    texto = _trechos_de_texto(caminho, conteudo)
    achados: dict[tuple[str, int, str], None] = {}
    for n, val in _tickers(TICKER_MAIUSC, linhas) + _tickers(TICKER_QUALQUER, texto):
        achados[("ticker", n, val)] = None
    for categoria, regex in (("ticker Yahoo", YAHOO), ("titulo com ano", TITULO_COM_ANO),
                             ("CNPJ", CNPJ), ("nome de instituicao", INSTITUICOES)):
        for n, linha in linhas:
            for m in regex.finditer(linha):
                achados[(categoria, n, m.group(0))] = None
    return list(achados)


def coletar_arquivos(root: Path) -> tuple[list[Path], list[str]]:
    """Devolve (arquivos a verificar, erros de configuração)."""
    erros, arquivos = [], []
    for pasta in PASTAS_OBRIGATORIAS:
        p = root / pasta
        if not p.is_dir():
            erros.append(f"pasta obrigatória ausente: {pasta}/")
            continue
        arquivos += [f for f in p.rglob("*")
                     if f.is_file() and f.suffix in EXTENSOES and "__pycache__" not in f.parts
                     and not any(f.relative_to(root).as_posix().startswith(x + "/") for x in PASTAS_EXCLUIDAS)]
    for padrao in SEEDS_GLOBS:
        arquivos += sorted(root.glob(padrao))
    return sorted(set(arquivos)), erros


def main(root: Path = ROOT) -> int:
    arquivos, erros = coletar_arquivos(root)
    for e in erros:
        print(f"ERRO: {e}")
    if not any(next(root.glob(p), None) for p in SEEDS_GLOBS):
        print("AVISO: nenhum seed de regras/parametros em etl/seeds/ (esperado só antes da Fase 1)")
    falhou = bool(erros)
    for arq in arquivos:
        for categoria, n, val in verificar_arquivo(arq):
            print(f"FALHA [{categoria}] {arq.relative_to(root).as_posix()}:{n}: {val}")
            falhou = True
    if falhou:
        print("check_no_hardcode: REPROVADO")
        return 1
    print(f"check_no_hardcode: OK ({len(arquivos)} arquivos em src/, app/, etl/ e seeds de regras)")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT))
