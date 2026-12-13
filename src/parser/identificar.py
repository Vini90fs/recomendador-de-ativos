"""Leitura do texto + base -> qual é o ativo e suas características. Puro: `base` é qualquer objeto com os métodos
emissores(), titulos_tesouro(), fiis(), fundos() e termos_busca(), cada um chamado só quando é preciso.

Nunca decide nada sobre o ativo: nome, ticker e CNPJ servem só para achar a linha na base."""
from __future__ import annotations

import re
from datetime import date

from src.engine.entrada import CAMPOS_BOOLEANOS, CAMPOS_INTEIROS, CAMPOS_REAIS, CAMPOS_TEXTO
from src.parser import emissor, tesouro
from src.parser import vocabulario as v
from src.parser.busca_fundo import buscar
from src.parser.extrair import Leitura, extrair

IDENTIFICADO, ESCOLHER, NAO_IDENTIFICADO = "identificado", "escolher", "nao_identificado"
CAMPOS = (*CAMPOS_TEXTO, *CAMPOS_REAIS, *CAMPOS_INTEIROS, *CAMPOS_BOOLEANOS)
DO_USUARIO = ("prazo_objetivo_anos", "perfil_investidor")
RENDA_FIXA = ("renda_fixa_bancaria", "credito_privado", "tesouro")
NENHUM = {"tipo": "nenhum"}
EXEMPLOS = ("Diga o tipo do ativo e o que souber dele: taxa, vencimento, liquidez e emissor "
            "(ex.: CDB do banco tal, 100% do CDI, liquidez diária), o código de negociação ou o nome do fundo.")


def _resultado(r: Leitura, status: str, car: dict | None = None, **extra) -> dict:
    """car sai só com campos do contrato. `escolha` de cada candidato volta em identificar(..., escolha=)."""
    base = {"status": status, "texto": r.original, "caracteristicas": car or {}, "vencimento": r.vencimento,
            "dados": None, "nome": None, "nao_encontrado": None, "candidatos": [], "avisos": r.avisos,
            "nao_entendido": ""}
    return {**base, **extra}


def _do_texto(r: Leitura, hoje: date, **fixos) -> dict:
    """Características escritas no texto. Duração solta é vencimento na renda fixa e horizonte no resto."""
    car = {**{c: x for c, x in r.car.items() if c in CAMPOS}, **fixos, "fonte_dados": "texto"}
    if r.duracao_meses is not None:
        if car.get("classe") in RENDA_FIXA:
            car["vencimento_ano"] = hoje.year + (hoje.month - 1 + r.duracao_meses) // 12
        else:
            car.setdefault("prazo_objetivo_anos", max(1, r.duracao_meses // 12))
    if r.vencimento and car.get("classe") in RENDA_FIXA:
        car["vencido"] = r.vencimento <= hoje
    return car


def _da_base(r: Leitura, linha: dict, hoje: date, **fixos) -> dict:
    """A base vence o texto; do texto ficam só o prazo do objetivo e o perfil. Divergência vira aviso."""
    texto = _do_texto(r, hoje, **fixos)
    car = {c: linha[c] for c in CAMPOS if linha.get(c) is not None}
    car.update({c: texto[c] for c in DO_USUARIO if c in texto}, fonte_dados="base", **fixos)
    for campo in ("liquidez_dias", "classe_fundo", "tipo_fii", "n_imoveis", "n_inquilinos", "n_regioes"):
        if texto.get(campo) is not None and car.get(campo) is not None and texto[campo] != car[campo]:
            r.avisos.append(f"O texto diz {campo} = {texto[campo]}, e a base diz {car[campo]}; usei o da base.")
    return car


def _candidato(tipo: str, id_, rotulo: str, **detalhe) -> dict:
    return {"rotulo": rotulo, "escolha": {"tipo": tipo, "id": id_}, **detalhe}


def _total(total: int, mostrados: int, nome: str, plural: str, dica: str) -> str:
    if total == 1:
        return f"1 {nome} combina com o texto."
    resto = f"; mostro {mostrados}. {dica} para ir direto." if total > mostrados else "."
    return f"{total} {plural} combinam com o texto{resto}"


# --------------------------------------------------------------------------- uma função por classe

def _tesouro(r: Leitura, base, hoje: date, escolha: dict, confirmar: bool = False) -> dict:
    titulos = base.titulos_tesouro()
    if escolha.get("tipo") == "tesouro":
        achado = {"titulo": next((t for t in titulos if [t["tipo_titulo"], t["vencimento"].isoformat()]
                                  == list(escolha["id"])), None), "candidatos": [], "total": 0, "aviso": None}
    elif escolha.get("tipo") == "nenhum":
        achado = {"titulo": None, "candidatos": [], "total": 0, "aviso": None}
    else:
        achado = tesouro.procurar(r, titulos)
        if confirmar and achado["titulo"]:
            achado = {"titulo": None, "candidatos": [achado["titulo"]], "total": 1, "aviso": "Você quis dizer o título do Tesouro Direto?"}
    if achado["candidatos"]:
        if achado["aviso"]:
            r.avisos.append(achado["aviso"])
        r.avisos.append(_total(achado["total"], len(achado["candidatos"]), "título", "títulos", "Escreva a data completa de vencimento"))
        return _resultado(r, ESCOLHER, candidatos=[
            _candidato("tesouro", [t["tipo_titulo"], t["vencimento"].isoformat()],
                       f"{t['tipo_titulo']}, vence em {t['vencimento']:%d/%m/%Y}") for t in achado["candidatos"]])
    t = achado["titulo"]
    if t:
        car = _da_base(r, t, hoje, classe="tesouro")
        car["vencido"] = t["vencimento"] <= hoje
        if not car["vencido"] and t.get("ativo") is False:
            r.avisos.append("Este título não aparece na última carga do Tesouro Direto: confirme se ainda está à venda.")
        return _resultado(r, IDENTIFICADO, car, dados=t, vencimento=t["vencimento"], nome=t.get("titulo") or t["tipo_titulo"])
    if confirmar:  # sem a palavra Tesouro e sem título parecido: não dá para afirmar que é Tesouro
        return _nao_identificado(r, hoje)
    tipo = tesouro.tipo_do_texto(r)
    # Emissor e tributação são da classe: todo título do Tesouro é do governo e tributado (ref_tesouro_tipos.csv).
    fixos = {"classe": "tesouro", "tipo": tipo, "emissor_segmento": "governo", "isento_ir": False}
    if tipo:
        fixos["indexador"] = v.INDEXADOR_DO_TIPO[tipo]
    return _resultado(r, IDENTIFICADO, _do_texto(r, hoje, **fixos), nome=r.original.strip(),
                      nao_encontrado=r.original.strip())


def _linha_emissor(r: Leitura, base, escolha: dict, avisar: bool = True) -> tuple[dict | None, list]:
    if not r.nome_emissor or escolha.get("tipo") == "nenhum":
        return None, []
    if escolha.get("tipo") == "emissor":
        return next((e for e in base.emissores() if e["cnpj_raiz"] == escolha["id"]), None), []
    achado = emissor.procurar(r.nome_emissor, base.emissores())
    if achado["candidatos"] and avisar:
        r.avisos.append(_total(achado["total"], len(achado["candidatos"]), "emissor", "emissores",
                               "Escreva o nome completo"))
    return achado["emissor"], achado["candidatos"]


def _renda_fixa_bancaria(r: Leitura, produto: dict, base, hoje: date, escolha: dict) -> dict:
    linha, candidatos = _linha_emissor(r, base, escolha)
    car = _do_texto(r, hoje, **produto)
    if candidatos:
        return _resultado(r, ESCOLHER, car, candidatos=[
            _candidato("emissor", e["cnpj_raiz"], e["nome"], segmento=e["emissor_segmento"]) for e in candidatos])
    car["emissor"] = linha["nome"] if linha else (r.nome_emissor or None)
    car["emissor_segmento"] = linha["emissor_segmento"] if linha else None
    if not r.nome_emissor:
        r.avisos.append("Não encontrei o nome do banco emissor no texto."
                        + (f" {r.distribuidor} foi lido como quem vende." if r.distribuidor else ""))
    elif r.distribuidor:
        r.avisos.append(f"Li {r.nome_emissor} como emissor e {r.distribuidor} como quem vende.")
    return _resultado(r, IDENTIFICADO, car, dados=linha,
                      nome=" ".join(p for p in (produto["tipo"].upper(), car["emissor"]) if p),
                      nao_encontrado=None if linha else (r.nome_emissor or None))


def _codigo_ou_nome(r: Leitura, base, hoje: date, escolha: dict) -> dict | None:
    """FII pela base: ticker, escolha ou nome. None quando não achou."""
    fiis = base.fiis()
    codigo = escolha["id"] if escolha.get("tipo") == "fii" else r.ticker
    linha = next((f for f in fiis if f["ticker"] == codigo), None) if codigo else None
    if linha is None and not codigo and escolha.get("tipo") != "nenhum":
        sobra = r.sobra.upper().strip()
        achados = [f for f in fiis if re.fullmatch(r"[A-Z0-9]{4}", sobra) and f["ticker"].startswith(sobra)]
        if not achados and (r.sobra or r.cnpj):
            busca = buscar(r.cnpj or r.nome_busca, fiis, base.termos_busca())
            achados = busca["candidatos"]
            linha = achados[0] if busca["unico"] else None
        if linha is None and achados:
            return _resultado(r, ESCOLHER, candidatos=[
                _candidato("fii", f["ticker"], f"{f['ticker']} - {f['nome']}") for f in achados])
    if linha is None:
        return None
    return _resultado(r, IDENTIFICADO, _da_base(r, linha, hoje, classe="fii"), dados=linha, nome=linha["ticker"])


def _ticker(r: Leitura, base, hoje: date, escolha: dict) -> dict:
    if achado := _codigo_ou_nome(r, base, hoje, escolha):
        return achado
    numero = int(re.search(r"\d+$", r.ticker)[0])
    classe = "fii" if r.fii else "acao" if r.acao or 3 <= numero <= 8 else None  # final do código: D45
    if r.fii or r.acao:
        r.avisos.append("Usei a classe que você informou, porque o código não está na base.")
    elif classe:
        r.avisos.append("Pela convenção da B3, código com este final é de ação. Não confirmei se ele existe.")
    elif numero == 11:
        r.avisos.append("Código com final 11 pode ser FII, ETF ou unit: sem dados, não suponho qual é.")
    car = _do_texto(r, hoje, classe=classe)
    if classe is None:
        car.pop("tipo_fii", None)
    return _resultado(r, IDENTIFICADO, car, nome=r.ticker, nao_encontrado=r.ticker)


def _fundo(r: Leitura, base, hoje: date, escolha: dict) -> dict | None:
    """None quando o texto não diz que é fundo e nada foi achado pelo nome."""
    linha, candidatos, total = None, [], 0
    if escolha.get("tipo") == "fundo":
        linha = next((f for f in base.fundos() if f["fundo_id"] == escolha["id"]), None)
    elif escolha.get("tipo") != "nenhum" and (r.cnpj or r.sobra):  # só termo genérico não identifica fundo
        achado = buscar(r.cnpj or r.nome_busca, base.fundos(), base.termos_busca())
        candidatos, total = achado["candidatos"], achado["total"]
        if achado["unico"] and (r.fundo or r.cnpj):
            linha = candidatos[0]
    if linha is None and candidatos:
        if total > len(candidatos):
            r.avisos.append(f"{total} fundos combinam com o texto; mostro os de mais cotistas. Escreva mais do nome para achar outro.")
        return _resultado(r, ESCOLHER, candidatos=[_candidato("fundo", f["fundo_id"], f["nome"]) for f in candidatos])
    if linha:
        detalhe = base.fundo(linha["fundo_id"]) or linha
        car = _da_base(r, detalhe, hoje, classe="fundo")
        car["emissor"] = detalhe.get("administrador")
        return _resultado(r, IDENTIFICADO, car, dados=detalhe, nome=detalhe["nome"])
    if not r.fundo:
        return None
    car = _do_texto(r, hoje, classe="fundo")
    if car.pop("percentual_cdi", None) is not None:
        r.avisos.append("Para usar a rentabilidade do fundo, escreva o percentual do CDI nos últimos 12 meses.")
    administrador, _ = _linha_emissor(r, base, escolha if escolha.get("tipo") != "nenhum" else {}, avisar=False)
    if administrador:
        car.update(emissor=administrador["nome"], emissor_segmento=administrador["emissor_segmento"])
        r.avisos.append(f"Considerei {administrador['nome']} como administrador do fundo: confirme.")
    return _resultado(r, IDENTIFICADO, car, nome=r.original.strip(), nao_encontrado=r.original.strip())


def _nao_identificado(r: Leitura, hoje: date) -> dict:
    lido = {c: x for c, x in _do_texto(r, hoje).items() if c != "fonte_dados" and x is not None}
    return _resultado(r, NAO_IDENTIFICADO, lido, avisos=[*r.avisos, EXEMPLOS], nao_entendido=r.sobra,
                      nao_encontrado=r.cnpj or r.sobra or None)


def _varios(r: Leitura, hoje: date) -> dict:
    """Mais de um ativo no texto: cada pedaço separado por "ou", "x", "vs", "e" vira uma opção."""
    pedacos = [p.strip(" ,;?") for p in re.split(r"\s+(?:ou|x|vs\.?|versus|e|contra)\s+|[;\n]", r.original, flags=re.I)]
    opcoes = [p for p in pedacos if p and _quantos(extrair(p, hoje)) == 1]
    if len(opcoes) < 2:
        r.avisos.append("Há mais de um ativo no texto. Escreva um por vez.")
        return _resultado(r, NAO_IDENTIFICADO)
    r.avisos.append("Há mais de um ativo no texto. Analiso um por vez.")
    return _resultado(r, ESCOLHER, candidatos=[_candidato("texto", p, p) for p in opcoes])


def _quantos(r: Leitura) -> int:
    return len(r.produtos) + bool(r.tesouro) + bool(r.ticker)


# --------------------------------------------------------------------------- entrada

def identificar(texto, base, hoje: date, escolha: dict | None = None) -> dict:
    """escolha: o dicionário `escolha` de um candidato devolvido antes, ou NENHUM ("nenhum destes")."""
    escolha = escolha or {}
    if escolha.get("tipo") == "texto":
        texto, escolha = escolha["id"], {}
    r = extrair(texto, hoje)
    if _quantos(r) > 1:
        return _varios(r, hoje)
    if r.tesouro:
        return _tesouro(r, base, hoje, escolha)
    if r.produtos:
        produto = r.produtos[0]
        if produto["classe"] == "renda_fixa_bancaria":
            return _renda_fixa_bancaria(r, produto, base, hoje, escolha)
        car = _do_texto(r, hoje, **produto)
        if produto["classe"] == "credito_privado":  # sem base de porte de empresa: o emissor fica só como texto (D36)
            car.update(emissor=r.nome_emissor or None, emissor_segmento=None)
            if not r.nome_emissor:
                r.avisos.append("Não encontrei o nome da empresa emissora no texto.")
            return _resultado(r, IDENTIFICADO, car, nome=r.original.strip(), nao_encontrado=r.nome_emissor or None)
        return _resultado(r, IDENTIFICADO, car, nome=r.original.strip())
    if r.ticker:
        return _ticker(r, base, hoje, escolha)
    if r.fii:
        return _codigo_ou_nome(r, base, hoje, escolha) or _resultado(
            r, IDENTIFICADO, _do_texto(r, hoje, classe="fii"), nome=r.original.strip(), nao_encontrado=r.original.strip())
    if r.fundo:
        return _fundo(r, base, hoje, escolha)
    if r.acao or r.car.get("tipo"):  # "ações da empresa tal", "ETF tal": sem código, só a classe informada
        return _resultado(r, IDENTIFICADO, _do_texto(r, hoje, classe="acao" if r.acao else None),
                          nome=r.original.strip(), nao_encontrado=r.sobra or r.original.strip())
    if r.car.get("indexador") in v.TESOURO_POR_INDEXADOR and not r.sobra and "percentual_cdi" not in r.car:
        return _tesouro(r, base, hoje, escolha, confirmar=True)
    if (r.sobra and "indexador" not in r.car) or r.cnpj or escolha:  # só um nome: pode ser de fundo ou de FII
        achado = None if escolha.get("tipo") == "fii" else _fundo(r, base, hoje, escolha)
        achado = achado or _codigo_ou_nome(r, base, hoje, escolha)
        if achado:
            return achado
    return _nao_identificado(r, hoje)
