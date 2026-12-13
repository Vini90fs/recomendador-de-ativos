"""Tela do recomendador. Só mostra: a leitura do texto, as regras e os dados vêm de src/consulta.py."""
import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("databricks").setLevel(logging.WARNING)
log = logging.getLogger("app")

from src import apresentacao as ap  # noqa: E402
from src.consulta import consultar  # noqa: E402
from src.data import auditoria  # noqa: E402
from src.data.db import FalhaNaBase, conexao  # noqa: E402
from src.engine import SEM_REGRA, ConfiguracaoInvalida  # noqa: E402
from src.parser.identificar import ESCOLHER, IDENTIFICADO, NENHUM  # noqa: E402

SEM_BASE = "Não consegui consultar a base agora. Tente de novo em instantes."
ESPERA = "Consultando o Databricks (se o warehouse estiver desligado, pode levar cerca de 30 segundos)..."
VEREDITOS = {
    "recomenda": (st.success, "✅ Recomenda"),
    "recomenda_com_condicao": (st.warning, "⚠️ Recomenda com condição"),
    "nao_recomenda": (st.error, "⛔ Não recomenda"),
    SEM_REGRA: (st.info, "A filosofia não tem regra para este caso"),
}
PRAZOS = {"Não informar": None, "Reserva de emergência": 0, "1 ano": 1, **{f"{n} anos": n for n in (2, 3, 4, 5, 7, 10, 15, 20, 30)}}
PERFIS = {"Não informar": None, "Iniciante": "iniciante", "Já invisto há algum tempo": "experiente"}
COR_ATIVO, COR_BENCHMARK = "#257de0", "#f47230"


def protegido(f):
    """Nenhuma falha chega à tela como erro do Python: o detalhe vai só para o log do servidor."""
    def seguro(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except FalhaNaBase:
            log.exception("Falha na base")
            st.error(SEM_BASE)
        except ConfiguracaoInvalida:
            log.exception("gold.regras ou gold.parametros com erro")
            st.error("As regras gravadas na base têm um erro de configuração. A análise fica suspensa até a correção.")
        except Exception:
            log.exception("Falha inesperada")
            st.error("Algo deu errado ao montar esta resposta. Tente escrever o ativo de outro jeito.")
        return None
    return seguro


def tabela(linhas: list[tuple[str, str]]) -> None:
    """st.table quebra a linha de nome longo; st.dataframe cortaria."""
    st.table([{"Item": k, "Valor": ap.escapar(v)} for k, v in linhas], hide_index=True)


@protegido
def analisar_pedido(pedido: dict) -> None:
    st.session_state.pop("resposta", None)
    with st.spinner(ESPERA):
        hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date()  # o servidor da hospedagem está em UTC
        st.session_state["resposta"] = consultar(pedido["texto"], hoje, pedido.get("escolha"), pedido["prazo"], pedido["perfil"])
    st.session_state["pedido"] = pedido


def mostrar_regra(x: dict) -> None:
    st.markdown(f"**{x['secao']} {ap.escapar(x['nome'])}**  \n{ap.escapar(x['mensagem'] or '')}")


def mostrar_veredito(r: dict) -> None:
    a = r["avaliacao"]
    caixa, titulo = VEREDITOS[a["veredito"]]
    texto = f"### {titulo}\n**{ap.escapar(r['nome'])}**"
    if a["objetivo"]:
        texto += f"  \nServe para: **{ap.escapar(a['objetivo'])}**"
    caixa(texto)
    if a["veredito"] == "nao_recomenda" and a["alternativa"]:
        st.markdown(f"**O que a filosofia aceita no lugar:** {ap.escapar(a['alternativa'])}")


def mostrar_regras(a: dict) -> None:
    decidiram = [x for x in a["regras_disparadas"] if x["efeito"] == a["veredito"]]
    outras = [x for x in a["regras_disparadas"] if x["efeito"] != a["veredito"]]
    if decidiram:
        st.subheader("Regras que decidiram")
        for x in decidiram:
            mostrar_regra(x)
    if outras:
        with st.expander(f"Outras regras verificadas ({len(outras)})"):
            for x in outras:
                mostrar_regra(x)
                st.caption(f"Sozinha, esta regra daria: {VEREDITOS[x['efeito']][1]}")


def mostrar_dividendos(d: dict) -> None:
    st.subheader("Dividend yield")
    if d.get("dy_12m") is None:
        st.info(f"Sem dividend yield calculado: {ap.motivo(d.get('dy_motivo_nulo'))}.")
        return
    st.metric("Últimos 12 meses", ap.pct(d["dy_12m"], 2))
    st.caption(ap.escapar(f"{ap.reais(d.get('proventos_12m'))} de proventos por cota sobre o preço de {ap.reais(d.get('preco'))}, "
                          f"do último negócio em {ap.data(d.get('data_ultimo_negocio'))}."))
    if d.get("dy_aviso"):
        st.warning(ap.escapar(d["dy_aviso"]))


def mostrar_equivalente(c: dict) -> None:
    e = ap.equivalente(c)
    if not e:
        return
    st.subheader("Equivalente bruto")
    st.metric("Um título tributado precisaria pagar", f"{ap.pct(e['bruto'])} do CDI")
    st.caption(f"{ap.pct(e['isento'])} do CDI, isento de IR. {e['prazo']}")
    cdb = st.number_input("Compare com um CDB do mesmo prazo (% do CDI)", min_value=0.0, max_value=1000.0, value=None, step=1.0,
                          placeholder="Ex.: 110")
    if cdb is None:
        return
    diferenca = cdb / 100 - e["bruto"]
    if abs(diferenca) < 0.0005:
        st.write("Os dois rendem praticamente o mesmo depois do imposto.")
    else:
        melhor = "o CDB" if diferenca > 0 else "o isento"
        st.write(f"Depois do imposto, rende mais **{melhor}**: o CDB paga {ap.pct(cdb / 100)} do CDI, e o isento equivale a "
                 f"{ap.pct(e['bruto'])}. A comparação é só de rentabilidade e não muda o veredito.")


def linha_do_grafico(fig, df, nome, cor, sufixo="") -> None:
    fig.add_scatter(x=df["data"], y=df["retorno"], name=nome, mode="lines", line={"color": cor, "width": 2},
                    hovertemplate="%{y:.1%}" + sufixo)
    fim = df.iloc[-1]
    fig.add_scatter(x=[fim["data"]], y=[fim["retorno"]], mode="markers", marker={"color": cor, "size": 8}, showlegend=False,
                    hoverinfo="skip")


def desenhar(fig, formato: str, alt: str) -> None:
    fig.update_layout(height=360, margin={"l": 0, "r": 8, "t": 8, "b": 0}, hovermode="x unified", separators=",.",
                      legend={"orientation": "h", "y": 1.12, "x": 0}, yaxis={"tickformat": formato, "zeroline": False},
                      xaxis={"tickformat": "%m/%Y", "hoverformat": "%d/%m/%Y"})
    st.plotly_chart(fig, config={"displayModeBar": False}, alt=alt)


def mostrar_grafico(r: dict) -> None:
    st.subheader("Rentabilidade histórica")
    if r["historico_falhou"]:
        st.warning("Não consegui consultar o histórico na base agora. O veredito não depende dele.")
        return
    h = r["historico"]
    if not h or (h["pontos"].empty and not h["janelas"]):
        st.info("Sem histórico de preço na base para este ativo.")
        return
    if h["janelas"]:
        st.dataframe(ap.tabela_janelas(h), hide_index=True, width="stretch")
    classe, rotulo = r["avaliacao"]["caracteristicas"]["classe"], ap.BENCHMARKS.get(h["benchmark"], "Benchmark")
    periodos = ap.periodos(h)
    if periodos:
        opcoes = list(periodos)
        escolhido = st.radio("Período do gráfico", opcoes, index=len(opcoes) - 1, horizontal=True)
        ativo, benchmark = ap.series(h, *periodos[escolhido])
        fig = go.Figure()
        linha_do_grafico(fig, ativo, ap.escapar_html(r["nome"]), COR_ATIVO)
        if len(benchmark):
            linha_do_grafico(fig, benchmark, rotulo, COR_BENCHMARK)
        desenhar(fig, ".0%", f"Retorno acumulado do ativo e de {rotulo}, {escolhido}")
        notas = {"fii": "Preço da cota com os proventos reinvestidos. O benchmark é um ETF, não o índice: a taxa dele já está descontada.",
                 "fundo": "Variação da cota do fundo, antes do imposto.",
                 "tesouro": "Variação do preço do título, antes do imposto. Quem leva até o vencimento recebe a taxa contratada."}
        st.caption(notas[classe])
        if len(benchmark):
            st.caption(f"{rotulo} na base até {h['pontos_benchmark']['data'].iloc[-1]:%d/%m/%Y}."
                       if h["benchmark"] != "ipca" else
                       f"IPCA em meses cheios, na base até {h['pontos_benchmark']['data'].iloc[-1]:%m/%Y}.")
        else:
            st.caption("Sem benchmark na base para o período.")
    elif classe == "tesouro" and "taxa" in h["pontos"] and h["pontos"]["taxa"].notna().any():
        taxas = h["pontos"].dropna(subset=["taxa"]).rename(columns={"taxa": "retorno"})
        fig = go.Figure()
        linha_do_grafico(fig, taxas, "Taxa de compra", COR_ATIVO, " ao ano")
        desenhar(fig, ".1%", "Histórico da taxa de compra do título")
        st.caption("Taxa de compra ao ano em cada dia. Não é rentabilidade.")


def mostrar_avisos(r: dict) -> None:
    for aviso in r["avisos"]:
        st.markdown(f"- {ap.escapar(aviso)}")


def mostrar_escolha(r: dict) -> None:
    st.subheader("Qual destes é o ativo?")
    mostrar_avisos(r)
    candidatos = r["candidatos"]
    opcoes = [*candidatos]
    if any(c["escolha"]["tipo"] != "texto" for c in candidatos):  # entre dois ativos digitados, não há "nenhum"
        opcoes.append({"rotulo": "NENHUM destes", "escolha": NENHUM})

    def rotulo(i: int) -> str:
        o = opcoes[i]
        return ap.escapar(o["rotulo"]) + (f" (segmento {o['segmento']} no Banco Central)" if o.get("segmento") else "")

    with st.form("escolha"):
        i = st.radio("Opções", range(len(opcoes)), format_func=rotulo, index=None, label_visibility="collapsed")
        if st.form_submit_button("Analisar este"):
            if i is None:
                st.warning("Escolha uma das opções.")
            else:
                analisar_pedido({**st.session_state["pedido"], "texto": r["texto"], "escolha": opcoes[i]["escolha"]})
                if "resposta" in st.session_state:
                    st.rerun()


@protegido
def mostrar_resposta(r: dict) -> None:
    if r["mensagem"]:
        st.markdown(f"**{ap.escapar(r['mensagem'])}**")
    if r["status"] == ESCOLHER:
        mostrar_escolha(r)
    elif r["status"] == IDENTIFICADO:
        mostrar_veredito(r)
        mostrar_avisos(r)
        a, d = r["avaliacao"], r["dados"]
        mostrar_regras(a)
        sem_regra = a["veredito"] == SEM_REGRA
        st.subheader("Características lidas" if sem_regra or not d else "Fundamentos")
        linhas = ap.fundamentos(r)
        if linhas:
            tabela(linhas)
        else:
            st.write("Nenhuma característica reconhecida no texto.")
        mostrar_equivalente(a["caracteristicas"])
        if a["caracteristicas"].get("classe") == "fii" and d:
            mostrar_dividendos(d)
        mostrar_grafico(r)
    else:
        mostrar_avisos(r)
        if linhas := ap.lidas(r["caracteristicas"]):
            st.subheader("Características lidas")
            tabela(linhas)
    if not r["auditada"]:
        st.caption("Esta consulta não foi registrada na auditoria, por uma falha na gravação. A resposta não muda.")


@protegido
def mostrar_auditoria() -> None:
    st.write("As 100 consultas mais recentes, lidas do Databricks. Esta aba é pública.")
    st.button("Atualizar")
    with st.spinner(ESPERA):
        with conexao() as sessao:
            linhas = auditoria.recentes(sessao.query)
    if not linhas:
        st.info("Nenhuma consulta registrada ainda.")
        return

    def regras(x: dict) -> str:
        return "; ".join(f"{g['secao']} {g['nome']}" for g in json.loads(x["regras"] or "[]"))
    vereditos = {k: v[1] for k, v in VEREDITOS.items()}
    sem_veredito = {"escolher": "Aguardando escolha", "nao_identificado": "Não identificado"}
    st.dataframe([{"Quando (Brasília)": x["quando"], "Entrada": x["entrada"],
                   "Veredito": vereditos.get(x["veredito"]) or sem_veredito.get(x["status"], x["status"]),
                   "Objetivo": x["objetivo"] or "—", "Regras": regras(x) or "—", "Características": x["caracteristicas"]}
                  for x in linhas], hide_index=True, width="stretch")


st.set_page_config(page_title="Recomendador de Ativos", page_icon="📊", layout="centered")
st.title("Recomendador de Ativos")
try:
    st.secrets.load_if_toml_exists()  # na hospedagem, leva os segredos ao ambiente; no computador, vale o .env
except Exception:
    log.exception("Falha ao ler os segredos da hospedagem")

aba_analise, aba_auditoria = st.tabs(["Analisar", "Auditoria"], on_change="rerun")
with aba_analise:
    with st.form("entrada"):
        texto = st.text_input("Que ativo você quer analisar?", max_chars=300,
                              placeholder="Ex.: CDB do banco tal, 110% do CDI, vencimento 2028; ou o código de um FII; ou o nome de um fundo")
        st.caption("🔓 O que você digitar fica registrado e aparece na aba Auditoria, que é pública. Não escreva dados pessoais.")
        coluna_prazo, coluna_perfil = st.columns(2)
        prazo = coluna_prazo.selectbox("Para quando é o dinheiro? (opcional)", list(PRAZOS))
        perfil = coluna_perfil.selectbox("Seu perfil (opcional)", list(PERFIS))
        enviado = st.form_submit_button("Analisar", type="primary")
    if enviado:
        if texto.strip():
            analisar_pedido({"texto": texto.strip(), "prazo": PRAZOS[prazo], "perfil": PERFIS[perfil]})
        else:
            st.session_state.pop("resposta", None)
            st.warning("Escreva um ativo para analisar.")
    if "resposta" in st.session_state:
        mostrar_resposta(st.session_state["resposta"])
with aba_auditoria:
    if aba_auditoria.open:
        mostrar_auditoria()
