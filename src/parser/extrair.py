"""Texto livre -> o que está escrito nele. Só regex, sem base de dados, e nunca lança exceção por causa do texto.

Cada trecho entendido é retirado; o que sobra é nome (de emissor, fundo ou FII) ou algo não entendido.
`hoje` chega como argumento: o parser não lê o relógio."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

from src.parser import vocabulario as v
from src.texto import normalizar

TAMANHO_MAXIMO = 500
NUM = r"(?<![\d.,])(\d{1,3}(?:[.,]\d+)?)"
# Nenhum título paga isto ao ano: acima, o número é percentual de um índice, não taxa.
PERCENTUAL_DE_INDICE = 0.5
CDI = r"(?:c\.?d\.?i|di)\b"
ANO = r"(20\d{2})"
RE_CNPJ = r"(?<!\d)\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}(?!\d)"
# Código de negociação: 4 caracteres e o número do tipo de papel (3 a 8 ação; 11 FII, ETF ou unit; 3x BDR).
CODIGO = r"([a-z][a-z0-9][a-z]{2})"
RE_TICKER = rf"\b(?!ipca|igpm|ntn){CODIGO}([3-8]|1\d|3\d)f?\b(?![%.,]\d|\s*%)"
# Há fundos com número também na quarta posição. Só com final 11, e nunca sobre sigla de produto ou de indexador
# colada a um número ("cdb110" é taxa).
RE_TICKER_COM_NUMERO = (r"\b(?!cdb|rdb|lc[ia]|lig|cr[ia]|coe|cdi|lft|ltn|ntn|pre|pos)"
                        r"([a-z][a-z0-9][a-z]\d)(11)\b(?![%.,]\d|\s*%)")
RE_TICKER_SEPARADO = rf"(?:{v.FII}|{v.ACAO})?\s*{CODIGO}[\s-]([3-8]|1\d|3\d)\s*\??"
# Até 25 caracteres entre o verbo e o prazo, sem atravessar outro dado do título.
LACUNA = r"(?:(?!praz|venc|cdb|lc[ia]|liquid)[^\d%]){0,25}?"
OBJETIVO = r"\b(?:objetivos?|metas?|daqui|usar|precis\w+|sacar|resgatar)\b"


@dataclass
class Leitura:
    """O que o texto diz. `car` usa os nomes do contrato do motor."""
    original: str = ""
    car: dict = field(default_factory=dict)
    produtos: list = field(default_factory=list)      # características de cada produto citado
    ticker: str | None = None
    cnpj: str | None = None
    vencimento: date | None = None                    # só quando dia, mês e ano são conhecidos
    vencimento_mes: int | None = None
    duracao_meses: int | None = None
    tesouro: bool = False
    tesouro_tipo: str | None = None
    cupom: bool = False
    fundo: bool = False
    fii: bool = False
    acao: bool = False
    nome_emissor: str = ""
    distribuidor: str = ""
    nome_busca: str = ""                              # texto para procurar fundo ou FII pelo nome
    sobra: str = ""
    avisos: list = field(default_factory=list)


def limpar(texto) -> str:
    if not isinstance(texto, str):
        return ""
    t = re.sub(r"[‐-―−]", "-", texto[:TAMANHO_MAXIMO])
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode("ascii").lower()
    t = re.sub(r"\bpor\s?cento\b", "%", re.sub(r"\bcem(?= por\s?cento)", "100", t))
    t = re.sub(r"\b(" + "|".join(v.NUMEROS) + r")(?= (?:anos?|mes(?:es)?)\b)", lambda m: str(v.NUMEROS[m[1]]), t)
    return re.sub(r"\s+", " ", t).strip()


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def _fracao(s: str) -> float:
    return round(_num(s) / 100, 6)


class _Texto:
    """Texto do qual os trechos entendidos vão sendo retirados."""

    def __init__(self, t: str):
        self.t = t

    def tirar(self, padrao: str):
        m = re.search(padrao, self.t)
        if m:
            self.t = f"{self.t[:m.start()]}  {self.t[m.end():]}"
        return m

    def tem(self, padrao: str) -> bool:
        return re.search(padrao, self.t) is not None


# --------------------------------------------------------------------------- objetivo e liquidez

def _objetivo(x: _Texto, r: Leitura, hoje: date) -> None:
    reserva = r"(?:reservas?(?: d[ea])? emergencias?|fundo de emergencia|(?:para|pra)(?: a)?(?: minha)? reserva\b(?: d[ea] emergencias?)?)"
    if x.tirar(rf"\bnao\b(?: \w+){{0,3}}? {reserva}"):
        pass
    elif x.tirar(rf"(?:\b(?:para|pra)(?: a| minha)? )?{reserva}"):
        r.car["prazo_objetivo_anos"] = 0
    if m := x.tirar(rf"{OBJETIVO}{LACUNA}(\d{{1,3}}) ?(anos?|mes(?:es)?)\b"):
        meses = int(m[1]) * (12 if m[2].startswith("ano") else 1)
        r.car.setdefault("prazo_objetivo_anos", max(1, meses // 12))  # 0 significa reserva de emergência
    elif m := x.tirar(rf"{OBJETIVO}{LACUNA}\b{ANO}\b"):
        if int(m[1]) >= hoje.year:
            r.car.setdefault("prazo_objetivo_anos", max(1, int(m[1]) - hoje.year))
    if x.tirar(r"\bnao sou (?:mais )?iniciante\b"):
        pass
    elif x.tirar(r"\b(?:sou |perfil )?iniciantes?\b|\b(?:estou )?comecando(?: a investir)?(?: agora)?\b"
                 r"|\bnunca investi\b|\bprimeiro investimento\b"):
        r.car["perfil_investidor"] = "iniciante"


def _liquidez(x: _Texto, r: Leitura) -> None:
    liq = r"(?:liquide[zs]|liq\.?)"
    if x.tirar(rf"\b(?:sem|nao tem|nao possui|nao ha) {liq}(?: diaria| imediata)?"
               rf"|\b(?:{liq}|resgate)(?: so| somente| apenas)? no vencimento\b"):
        return
    unidade = {"d": 1, "m": 30, "a": 365}
    if (m := x.tirar(rf"\b(?:{liq}|resgate)(?: diari[ao])?,?(?: so| somente| apenas)? (?:apos|depois de|a partir de) "
                     r"(\d{1,3}) (dias?|mes(?:es)?|anos?)\b")):
        r.car["liquidez_dias"] = int(m[1]) * unidade[m[2][0]]
        return
    carencia = x.tirar(r"\bcarencia(?: de)? (\d{1,3}) (dias?|mes(?:es)?|anos?)\b"
                       r"|\b(\d{1,3}) (dias?|mes(?:es)?|anos?) de carencia\b")
    diaria = x.tirar(rf"\b{liq} (?:e )?(?:diaria|imediata)\b|\bresgate (?:diario|imediato)\b|\bdiaria\b")
    if carencia:
        n, u = (carencia[1], carencia[2]) if carencia[1] else (carencia[3], carencia[4])
        r.car["liquidez_dias"] = int(n) * unidade[u[0]]
    elif diaria:
        r.car["liquidez_dias"] = 0
    if m := x.tirar(r"\bd ?\+ ?(\d{1,3})\b|\bd(\d{1,3})\b"):
        r.car.setdefault("liquidez_dias", int(m[1] or m[2]))
    elif m := x.tirar(rf"\b(?:{liq}|resgate)(?: de| em)? (\d{{1,3}}) dias?\b"
                      rf"|\b(\d{{1,3}}) dias? (?:de {liq}|(?:para|pra|de) resgat\w+)"):
        r.car.setdefault("liquidez_dias", int(m[1] or m[2]))


# --------------------------------------------------------------------------- vencimento

def _seculo(ano: str) -> int:
    return int(ano) if len(ano) == 4 else 2000 + int(ano)


def _vencimento(x: _Texto, r: Leitura) -> None:
    antes = r"(?:\b(?:vence\w*|vencimento|venc\.?|vcto\.?)(?: em| para| no dia| dia| de)?:? )?"
    meses = "|".join(v.MESES)
    dia = mes = ano = None
    if m := x.tirar(antes + r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4}|\d{2})\b"):
        dia, mes, ano = int(m[1]), int(m[2]), _seculo(m[3])
    elif m := x.tirar(antes + r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"):
        dia, mes, ano = int(m[3]), int(m[2]), int(m[1])
    elif m := x.tirar(antes + rf"\b(\d{{1,2}}) de ({meses})[a-z]*(?: de |/| )(\d{{4}})\b"):
        dia, mes, ano = int(m[1]), v.MESES[m[2]], int(m[3])
    elif m := x.tirar(antes + r"\b(\d{1,2})/(\d{4})\b"):
        mes, ano = int(m[1]), int(m[2])
    elif m := x.tirar(antes + r"\b(0?[1-9]|1[0-2])/(\d{2})\b(?!/)"):
        mes, ano = int(m[1]), _seculo(m[2])
    elif m := x.tirar(antes + rf"\b({meses})[a-z]*(?: de |/| )(\d{{4}}|\d{{2}})\b(?! ?%)"):
        mes, ano = v.MESES[m[1]], _seculo(m[2])
    elif m := (x.tirar(r"\b(?:vence\w*|vencimento|venc\.?|vcto\.?)(?: em| para| de)?:? ?((?:19|20)\d{2})\b")
               or x.tirar(rf"(?<![\d.,]){ANO}\b(?![.,]\d| ?%)")):
        ano = int(m[1])
    elif m := x.tirar(r"\b(?:vence\w*|vencimento|venc\.?)(?: em)? (\d{2})\b(?! ?(?:%|anos?|mes|dias?))"):
        ano = _seculo(m[1])
    elif m := x.tirar(r"\b(?:prazo (?:de )?|vence\w* em |vencimento em |por |em |de )?(\d{1,3}) ?(anos?|mes(?:es)?)\b"):
        r.duracao_meses = int(m[1]) * (12 if m[2].startswith("ano") else 1)
        return
    if ano is None:
        return
    r.car["vencimento_ano"] = ano
    if x.tem(rf"(?<![\d.,/]){ANO}\b(?![.,]\d| ?%)"):
        r.avisos.append(f"Há mais de um ano no texto; usei {ano} como vencimento.")
    if mes is not None and not 1 <= mes <= 12:
        r.avisos.append(f"Não entendi o mês do vencimento; usei só o ano ({ano}).")
        return
    r.vencimento_mes = mes
    if dia is not None:
        try:
            r.vencimento = date(ano, mes, dia)
        except ValueError:
            r.avisos.append(f"A data de vencimento não existe no calendário; usei {mes:02d}/{ano}.")


# --------------------------------------------------------------------------- indexador e taxa

def _rentabilidade_informada(x: _Texto, r: Leitura) -> None:
    """Fundo: "rendeu 98% do CDI em 12 meses". Só vale com a janela de 12 meses escrita."""
    janela = r"(?:(?:n?os )?ultimos )?(?:12 meses|1 ano)|(?:no )?ultimo ano"
    if m := x.tirar(rf"{NUM} ?%? ?(?:do )?{CDI} (?:em |nos? |de )?(?:{janela})\b"):
        r.car["rentab_vs_cdi_12m"] = _fracao(m[1])


def _taxa(x: _Texto, r: Leitura) -> None:
    c = r.car
    if m := (x.tirar(rf"\b{CDI} ?(?:\+|mais) ?{NUM} ?%?") or x.tirar(rf"{NUM} ?% ?(?:\+|mais) ?(?:o )?{CDI}")):
        c["indexador"], c["taxa"] = "cdi", _fracao(m[1])
    elif m := (x.tirar(rf"{NUM} ?%? ?(?:d[oae] )?{CDI}") or x.tirar(rf"\b{CDI} ?(?:a |de |em )?{NUM}\b ?%?(?! ?a\.?a)")):
        c["indexador"] = "cdi"
        # "1,10 do CDI", sem o símbolo, é múltiplo: 110%.
        c["percentual_cdi"] = _num(m[1]) if "%" not in m[0] and _num(m[1]) < 3 else _fracao(m[1])
    for nome, termo in (("ipca", r"(?:\bipca|\binflacao)"), ("igpm", r"\bigp-?m"), ("selic", r"\bselic")):
        if "indexador" in c or not x.tem(termo):
            continue
        c["indexador"] = nome
        m = (x.tirar(rf"{termo}\b ?(?:\+|mais)? ?{NUM}(?!\d) ?%?") or x.tirar(rf"{NUM} ?% ?(?:\+|mais) ?(?:o |a )?{termo}\b"))
        if m:
            c["taxa"] = _fracao(m[1])
        else:
            x.tirar(rf"{termo}\b ?\+?")
    if "indexador" not in c:
        if x.tirar(r"\bpre[\s-]?fix\w*|\bpre\b"):
            c["indexador"] = "prefixado"
        elif x.tirar(r"\bpos[\s-]?fix\w*|\bpos\b") or (not r.fundo and x.tirar(r"\bcdi\b")):
            c["indexador"] = "cdi"
    x.tirar(r"\bpos[\s-]?fix\w*")
    anual = r"(?:a\.? ?a\b\.?|ao ano\b)"
    if m := x.tirar(rf"{NUM} ?% ?(a\.? ?m\b\.?|ao mes\b)"):
        c.setdefault("indexador", "prefixado")
        r.avisos.append("A taxa está ao mês; li o título como prefixado e não usei o número.")
    elif m := x.tirar(rf"{NUM} ?% ?({anual})?"):
        valor = _fracao(m[1])
        if "indexador" in c:
            if valor >= PERCENTUAL_DE_INDICE and c["indexador"] != "cdi":
                r.avisos.append(f"Li o indexador ({c['indexador']}), mas não usei o percentual de {m[1]}%.")
            elif "percentual_cdi" not in c:
                c.setdefault("taxa", valor)
        elif m[2]:
            c["indexador"], c["taxa"] = "prefixado", valor
            r.avisos.append("A taxa está ao ano e sem indexador; li como prefixado.")
        elif valor >= PERCENTUAL_DE_INDICE:
            c["indexador"], c["percentual_cdi"] = "cdi", valor
            r.avisos.append("O percentual está sem indexador; li como percentual do CDI.")
        else:
            r.avisos.append("O percentual está sem indexador, e não dá para saber se é prefixado.")
    x.tirar(anual)


# --------------------------------------------------------------------------- produto

def _ticker(x: _Texto) -> str | None:
    m = re.fullmatch(RE_TICKER_SEPARADO, x.t.strip())
    if m:
        x.t = ""
        return (m[1] + m[2]).upper()
    m = x.tirar(RE_TICKER) or x.tirar(RE_TICKER_COM_NUMERO)
    return (m[1] + m[2]).upper() if m else None


def _produtos(x: _Texto, r: Leitura) -> None:
    """Classe e tipo. Num fundo, os outros termos (debêntures, previdência, ações) só qualificam o fundo."""
    if x.tem(v.FII):
        r.fii = True
        if x.tem(r"\bfiagro"):
            r.car["tipo_fii"] = "agro"
        x.tirar(v.FII)
    elif r.ticker is None and x.tem(v.FUNDO):
        r.fundo = True
    if r.fii or r.ticker:
        for padrao, tipo in v.TIPOS_FII:
            if x.tirar(padrao):
                r.car.setdefault("tipo_fii", tipo)
        if x.tirar(v.INQUILINO_UNICO):
            r.car["n_inquilinos"] = 1
        for campo, termo in (("n_imoveis", r"imove(?:l|is)"), ("n_inquilinos", r"inquilinos?"),
                             ("n_regioes", r"(?:estados?|regi(?:ao|oes))")):
            if m := x.tirar(rf"\b(\d{{1,4}}) {termo}\b"):
                r.car.setdefault(campo, int(m[1]))
    if r.fundo:
        for padrao, classe in v.CLASSES_FUNDO:
            if x.tirar(padrao):
                r.car.setdefault("classe_fundo", classe)
        x.tirar(v.FUNDO)
        return

    for padrao, car in v.PRODUTOS:
        if x.tem(padrao):
            while x.tirar(padrao):
                pass
            r.produtos.append(car)
    programas = v.TESOURO_PROGRAMAS if x.tem(v.TESOURO) or x.tem(r"\b(?:renda|educa) ?\+") else []
    for padrao, tipo in v.TESOURO_SIGLAS + programas:
        if r.tesouro_tipo is None and x.tirar(padrao):
            r.tesouro, r.tesouro_tipo = True, tipo
    if x.tirar(v.TESOURO):
        r.tesouro = True
    if not r.produtos and not r.tesouro:
        for padrao, car in v.PRODUTOS_FRACOS:
            if x.tirar(padrao):
                r.produtos.append(car)
                break
    if x.tirar(r"\bnao (?:e )?isent[oa]\b"):
        pass
    elif x.tirar(v.ISENTO):
        r.car["isento_ir"] = True
    if x.tirar(v.ACAO):
        r.acao = True
    for padrao, tipo in v.OUTROS_LISTADOS:
        if x.tirar(padrao):
            r.car["tipo"] = tipo


# --------------------------------------------------------------------------- nomes

def _palavras(t: str) -> list[str]:
    return [p for p in normalizar(t).lower().split() if p not in v.PALAVRAS and not p.isdigit()]


def _como_digitado(original: str, palavras: list[str]) -> str:
    """As palavras na grafia do usuário, para a mensagem."""
    restantes, saida = list(palavras), []
    for p in original.split():
        partes = normalizar(p).lower().split()
        if partes and all(q in restantes for q in partes):
            for q in partes:
                restantes.remove(q)
            saida.append(p.strip(",.;:?!") if len(partes) == 1 else p.strip(",;:?!"))
    return " ".join(saida) or " ".join(palavras)


def _nomes(x: _Texto, r: Leitura) -> None:
    """Separa emissor de distribuidor: "banco A pela B" é emitido por A; "na B" sozinho, por B."""
    venda = r"\b(?:pel[ao]|via|atraves d[ao]|distribuid[oa] (?:pel[ao]|por)|(?:n?[ao] )?corretora)\b"
    partes = re.split(venda, x.t, maxsplit=1)
    emissor, vendedor = _palavras(partes[0]), _palavras(partes[1]) if len(partes) > 1 else []
    if not vendedor and (m := re.search(r"^(.*)\bn[ao]s?\b(.*)$", partes[0])):
        a, b = _palavras(m[1]), _palavras(m[2])
        if a and b:
            emissor, vendedor = a, b
    r.nome_emissor = _como_digitado(r.original, emissor) if emissor else ""
    r.distribuidor = _como_digitado(r.original, vendedor) if vendedor else ""
    r.sobra = " ".join(x for x in (r.nome_emissor, r.distribuidor) if x)


def extrair(texto, hoje: date) -> Leitura:
    r = Leitura(original=texto[:TAMANHO_MAXIMO] if isinstance(texto, str) else "")
    x = _Texto(limpar(texto))
    if m := x.tirar(RE_CNPJ):
        r.cnpj = re.sub(r"\D", "", m[0])
    x.tirar(v.FRASES)
    while x.tirar(r"\br\$ ?\d[\d.,]*(?: ?(?:mil|milhao|milhoes|k)\b)?|\b\d[\d.,]* ?(?:(?:mil|milhao|milhoes)\b(?: (?:de )?reais)?|reais\b)"):
        pass
    r.ticker = _ticker(x)
    _objetivo(x, r, hoje)
    _liquidez(x, r)
    _rentabilidade_informada(x, r)
    _vencimento(x, r)
    r.nome_busca = " ".join(p for p in normalizar(x.t).lower().split() if p not in v.PALAVRAS or p in ("renda", "fixa"))
    r.cupom = x.tirar(v.CUPOM) is not None
    _produtos(x, r)
    _taxa(x, r)
    _nomes(x, r)
    return r
