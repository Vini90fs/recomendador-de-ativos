"""Vocabulário do parser: como cada TIPO de produto aparece no texto. Nenhum nome de ativo ou de instituição.

As expressões rodam sobre o texto já em minúsculas e sem acento (extrair.limpar)."""
from __future__ import annotations

RF, CP = "renda_fixa_bancaria", "credito_privado"

# (expressão, características que o termo determina). Isenção de IR é do tipo do título, por lei.
PRODUTOS = [
    (r"\bcoes?\b|\boperac(?:ao|oes) estruturadas?\b|\bprodutos? estruturados?\b",
     {"classe": "estruturado", "tipo": "coe"}),
    (r"\bpoupan[cs]as?\b", {"classe": "poupanca", "tipo": "poupanca"}),
    (r"\brende[\s-]*facil\b", {"classe": "poupanca", "tipo": "rende_facil"}),
    (r"\bcdbs?\b|\bcertificados? de depositos? bancarios?\b", {"classe": RF, "tipo": "cdb", "isento_ir": False}),
    (r"\brdbs?\b", {"classe": RF, "tipo": "rdb", "isento_ir": False}),
    (r"\blcis?\b|\bletras? de credito imobiliario\b", {"classe": RF, "tipo": "lci", "isento_ir": True}),
    (r"\blcas?\b|\bletras? de credito do agro\w*", {"classe": RF, "tipo": "lca", "isento_ir": True}),
    (r"\bligs?\b|\bletras? imobiliarias? garantidas?\b", {"classe": RF, "tipo": "lig", "isento_ir": True}),
    (r"\blcs?\b|\bletras? de cambio\b", {"classe": RF, "tipo": "lc", "isento_ir": False}),
    (r"\bdeb[ei]n?tur[ea]s?\b", {"classe": CP, "tipo": "debenture"}),
    (r"\bcris?\b|\bcertificados? de recebiveis imobiliarios\b", {"classe": CP, "tipo": "cri", "isento_ir": True}),
    (r"\bcras?\b|\bcertificados? de recebiveis do agro\w*", {"classe": CP, "tipo": "cra", "isento_ir": True}),
    (r"\bvgbl\b", {"classe": "previdencia", "tipo": "vgbl"}),
    (r"\bpgbl\b", {"classe": "previdencia", "tipo": "pgbl"}),
]
# Só valem quando nenhum produto acima aparece ("COE de dólar" é COE).
PRODUTOS_FRACOS = [
    (r"\bprevidencias?(?: privadas?)?\b", {"classe": "previdencia"}),
    (r"\bdolar(?:es)?\b|\busd?\b|\bus\$", {"classe": "dolar"}),
]
ISENTO = r"\bincentivad[oa]s?\b|\bisent[oa]s?\b"

# Tesouro: termo -> coluna `tipo` de gold.tesouro_titulos. O primeiro que casa vence.
TESOURO = r"\bte[sz]ou?ros?(?: direto)?\b"
TESOURO_SIGLAS = [
    (r"\bntn[\s-]?b[\s-]*princ\w*", "tesouro_ipca"), (r"\bntn[\s-]?b\b", "tesouro_ipca_juros_semestrais"),
    (r"\bntn[\s-]?f\b", "tesouro_prefixado_juros_semestrais"), (r"\bntn[\s-]?c\b", "tesouro_igpm_juros_semestrais"),
    (r"\blft\b", "tesouro_selic"), (r"\bltn\b", "tesouro_prefixado"),
]
TESOURO_PROGRAMAS = [(r"\brenda\s*(?:\+|mais\b)", "tesouro_renda"), (r"\beduca\s*(?:\+|mais\b)", "tesouro_educa")]
TESOURO_POR_INDEXADOR = {"selic": "tesouro_selic", "prefixado": "tesouro_prefixado", "ipca": "tesouro_ipca",
                         "igpm": "tesouro_igpm_juros_semestrais"}
INDEXADOR_DO_TIPO = {"tesouro_selic": "selic", "tesouro_prefixado": "prefixado",
                     "tesouro_prefixado_juros_semestrais": "prefixado", "tesouro_ipca": "ipca",
                     "tesouro_ipca_juros_semestrais": "ipca", "tesouro_igpm_juros_semestrais": "igpm",
                     "tesouro_renda": "ipca", "tesouro_educa": "ipca"}
CUPOM = r"\b(?:com )?(?:juros semestrais|cupom|cupons)\b"

FII = r"\bfiis?\b|\bfundos? (?:de investimentos? )?imobiliarios?\b|\bfiagros?\b"
TIPOS_FII = [
    (r"\bfiagros?\b|\bagro\w*", "agro"), (r"\bfundos? de fundos\b|\bfofs?\b", "fundo_de_fundos"),
    (r"\bdesenvolvimento\b", "desenvolvimento"), (r"\binfra(?:estrutura)?\b", "infraestrutura"),
    (r"\bpapel\b|\brecebiveis\b", "papel"), (r"\btijolos?\b", "tijolo"), (r"\bhibridos?\b", "hibrido"),
]
INQUILINO_UNICO = r"\b(?:inquilino unico|mono[\s-]?inquilino|um inquilino so)\b"

FUNDO = r"\bfundos?\b|\bfirf\b|\bfic\b|\bfidcs?\b"
CLASSES_FUNDO = [
    (r"\bfundos? de fundos\b", "fof"), (r"\bmulti\s?mercados?\b", "multimercado"), (r"\bac(?:ao|oes)\b", "acoes"),
    (r"\bcambia(?:l|is)\b|\bdolar\b", "cambial"), (r"\bdi\b|\breferenciad[oa]\b", "di"),
    (r"\brenda fixa\b|\brf\b|\bfirf\b", "renda_fixa"),
]
ACAO = r"\bac(?:ao|oes)\b"
OUTROS_LISTADOS = [(r"\betfs?\b", "etf"), (r"\bbdrs?\b", "bdr"), (r"\bunits?\b", "unit")]

# Palavras que dizem que tipo de instituição é, o porte ou o alcance, e não qual é. Aparecem no nome de muitas
# ("sociedade de crédito ao microempreendedor e à empresa de pequeno porte"), então sozinhas não identificam nenhuma.
INSTITUICAO_GENERICA = frozenset(
    "BANCO BANCOS BCO FINANCEIRA FINANCEIRO FINANCEIRAS SOCIEDADE COOPERATIVA COOPERATIVAS CORRETORA DISTRIBUIDORA "
    "ASSOCIACAO AGENCIA COMPANHIA CIA GRUPO HOLDING INSTITUICAO PAGAMENTO PAGAMENTOS CREDITO CREDITOS FINANCIAMENTO "
    "FINANCIAMENTOS INVESTIMENTO INVESTIMENTOS ARRENDAMENTO MERCANTIL HIPOTECARIA IMOBILIARIO IMOBILIARIA POUPANCA "
    "EMPRESTIMO EMPRESTIMOS TITULOS VALORES MOBILIARIOS CAMBIO FOMENTO DESENVOLVIMENTO MUTUO LIVRE ADMISSAO "
    "EMPRESA EMPRESAS MICROEMPREENDEDOR MICROEMPRESA PORTE PEQUENO PEQUENA PEQUENOS PEQUENAS MEDIO MEDIA GRANDE "
    "GRANDES MULTIPLO COMERCIAL DIGITAL RAPIDO BRASIL BRASILEIRO BRASILEIRA NACIONAL LIMITADA LTDA SA S A AO AOS "
    "AS E DE DO DA DOS DAS EM COM".split())

MESES = {"jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6, "jul": 7, "ago": 8, "set": 9, "out": 10,
         "nov": 11, "dez": 12}
NUMEROS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7,
           "oito": 8, "nove": 9, "dez": 10, "doze": 12, "quinze": 15, "vinte": 20}

# Frases e palavras de conversa, sem informação sobre o ativo.
FRASES = (r"\bvale(?: mesmo)? (?:a )?pena\b|\bo que (?:voces? )?ach\w+(?: d[eao]| sobre)?\b|\bo que (?:me )?diz\w*\b"
          r"|\be (?:um |uma )?bo[am](?: opcao| investimento| negocio)?\b|\bcapital protegido\b")
PALAVRAS = frozenset(
    "oi ola tudo bem tenho temos sou estou nao sim melhor quanto quando cliente bom dia boa tarde noite quero queria gostaria posso devo pode comprar compro investir invisto aplicar "
    "aplico colocar coloco deixar deixo dinheiro grana meu minha meus minhas eu me um uma uns o a os as de da do das "
    "dos em no na nos nas para pra pro por com que qual e ou se ao aos ate vence vencimento vencendo venc prazo taxa "
    "rende rendendo rendimento pagando paga pagar juros titulo titulos liquidez resgate objetivo investimento "
    "investimentos aposentadoria agora hoje esse essa este esta isso sobre analise analisar recomenda recomendam "
    "recomendacao opiniao seria ser esta foi tem ter aa am ano anos mes meses mais menos fixa renda privado privada "
    "emitido emitida emissao corretora".split())
