# Recomendador de Ativos (desafio técnico Arko)

Contexto permanente para o Claude Code. Leia este arquivo e `desafio-tecnico-recomendador-de-ativos.md` (enunciado, na raiz) antes de qualquer tarefa.

**Prazo final:** terça, 15/12/2026, 23h59. Prefira entrega menor e bem feita a entrega grande e frágil.

\---

## 1\. Regras invioláveis (quebrar qualquer uma desclassifica a entrega)

1. **Nenhum julgamento por nome de ativo.** Proibido `if ticker == ...`, listas/dicts de tickers aprovados ou reprovados, ou qualquer lógica que dependa do nome de um ativo específico. O julgamento usa só **características** (classe, emissor\_segmento, indexador, liquidez, vencimento, tipo de FII etc.). Ramificar por **classe** ou **tipo** é permitido; por **ativo**, nunca.
2. **Regras e limites são dados.** Vivem nas tabelas Delta `gold.regras` e `gold.parametros`. Trocar um limite (ex.: piso de 100% do CDI, ano 2040) é um UPDATE na tabela, sem mexer em código.
3. **O veredito sai só do motor de regras.** Se houver LLM, ele apenas extrai características do texto digitado ou redige a explicação. Nunca decide nem altera o veredito.
4. **Todo dado exibido vem do Databricks em tempo de execução**, via SQL Warehouse (`databricks-sql-connector`). Proibido copiar dados para CSV, SQLite, JSON ou qualquer arquivo/banco dentro do app. Cache em memória só com TTL curto e só se eu autorizar.
5. **Ativo desconhecido ou fora da base nunca gera erro na tela.** Resposta honesta: "não encontrei dados de X; pelas características informadas, a regra diz…".
6. **Segredos** (token Databricks, chave de LLM) só em `.env` / secrets da hospedagem. Nunca commitar. `.env` sempre no `.gitignore`.
7. **Nunca inventar dados.** Se uma fonte falhar (rede, formato mudou, 404), pare e me reporte. CSVs de referência manuais só com fonte documentada e minha aprovação.

## 2\. Decisões do projeto (EDITÁVEIS: confirme ou altere antes da Fase 1)

* **Classes:** renda fixa bancária (CDB/LCI/LCA, características extraídas do texto + `ref\_emissores`), Tesouro Direto, fundos (CVM), **FII completo** (dados, gráfico, DY). Ação: regras na tabela + reconhecimento do ticker; sem histórico, cai no fallback honesto. Se sobrar tempo, completar ação.
* **Banco grande** = segmento prudencial **S1** do Banco Central.
* **Empresa gigante** (crédito privado) = **empresa listada no Ibovespa com valor de mercado acima de R$ 50 bilhões.**
* **Benchmarks:** CDI (RF pós e fundos RF), IPCA (IPCA+), Ibovespa (ação), IFIX ou ETF proxy documentado (FII).
* **Conflitos entre regras da filosofia:** cada decisão registrada em `docs/decisoes.md`, com a seção do enunciado citada.

## 3\. Stack

* Python 3.11. Databricks Free Edition, Unity Catalog: catálogo `arko`, schemas `bronze`, `silver`, `gold`.
* ETL em notebooks formato fonte `.py` na pasta `etl/`, orquestrados por um Job (definição versionada no repo) e um `etl/00\_run\_all.py` que reconstrói tudo do zero.
* App: Streamlit + `databricks-sql-connector` + plotly.
* Testes: pytest. O motor de regras é Python puro, testável sem Databricks (recebe regras e características como dados).

## 4\. Estrutura do repo

```
etl/                 notebooks bronze -> silver -> gold, 00\_run\_all.py
etl/seeds/           CSVs de referência manuais (com fonte no cabeçalho) e seed de regras
src/engine/          motor de regras (puro, sem I/O)
src/parser/          entrada livre -> dict de características
src/data/            acesso ao Databricks (única camada que faz SQL)
app/                 Streamlit
tests/               pytest (motor, parser)
scripts/check\_no\_hardcode.sh
docs/decisoes.md     decisões e conflitos da filosofia
docs/PROGRESSO.md    log por fase: o que foi feito, evidências, pendências
README.md
```

## 5\. Contrato do motor de regras

**Características padronizadas** (dict; campos ausentes = `None`): `classe`, `tipo`, `emissor`, `emissor\_segmento`, `indexador`, `taxa`, `percentual\_cdi`, `vencimento\_ano`, `liquidez\_dias`, `isento\_ir`, `setor`, `tipo\_fii`, `n\_imoveis`, `n\_inquilinos`, `n\_regioes`, `historico\_anos`, `classe\_fundo`, `rentab\_vs\_cdi\_12m`, `fonte\_dados` (`base` | `texto`).

**`gold.regras`:** `regra\_id`, `secao` (ex.: "4.3"), `nome` (ex.: "FGC não é carta branca"), `classe\_alvo` (ou `\*`), `condicao` (JSON, ver abaixo), `efeito` (`recomenda` | `recomenda\_com\_condicao` | `nao\_recomenda`), `objetivo` (ex.: "reserva de emergência"), `mensagem`, `alternativa`, `prioridade`, `ativa`.

**`condicao`:** `{"todas": \[...]}` ou `{"alguma": \[...]}`, aninháveis. Cada item: `{"campo": "...", "op": "eq|ne|in|nin|gt|gte|lt|lte|is\_null|not\_null", "valor": ...}` ou `"param": "<chave em gold.parametros>"` no lugar de `valor`.

**`gold.parametros`:** `chave`, `valor`, `tipo`, `descricao` (ex.: `piso\_cdi\_fundo\_rf = 1.00`, `ano\_max\_vencimento = 2040`, `segmentos\_banco\_grande = \["S1"]`, tabela regressiva de IR).

**Combinação:** `nao\_recomenda` > `recomenda\_com\_condicao` > `recomenda`. A resposta lista **todas** as regras que dispararam (id, seção, nome, mensagem) e, se não recomenda, a `alternativa`. Sem nenhuma regra disparada: "sem regra aplicável", nunca um veredito inventado.

## 6\. Como trabalhar

1. **Uma fase por vez**, conforme `PROMPTS\_FASES.md`. Não avance de fase sem meu OK.
2. **Comece cada fase com um plano** (arquivos, tabelas, riscos, como vai validar) e **espere minha aprovação** antes de escrever código.
3. Commits pequenos, mensagens no padrão `feat:`, `fix:`, `docs:`, `test:`.
4. **Ao terminar uma fase:** rode testes e validações e mostre evidências reais (contagem de linhas, amostra de query, saída do pytest); rode `scripts/check\_no\_hardcode.sh`; atualize `docs/PROGRESSO.md`; me dê um resumo de 5 a 10 linhas explicando o que foi feito e por quê, para eu usar na apresentação.
5. **Ambiguidade no enunciado:** pergunte. Não decida em silêncio.
6. **Erro que não resolver em 2 tentativas:** pare e me explique o problema e as opções.
7. Não altere decisões da seção 2 por conta própria.

