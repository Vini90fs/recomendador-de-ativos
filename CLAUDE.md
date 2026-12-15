# Recomendador de Ativos (desafio técnico Arko)

Contexto permanente para o Claude Code. Leia este arquivo e `desafio-tecnico-recomendador-de-ativos.md` (enunciado, na raiz) antes de qualquer tarefa.

**Prazo final:** terça, 15/12/2026, 23h59. Prefira entrega menor e bem feita a entrega grande e frágil.

---

## 1. Regras invioláveis (quebrar qualquer uma desclassifica a entrega)

1. **Nenhum julgamento por nome de ativo.** Proibido `if ticker == ...`, listas/dicts de tickers aprovados ou reprovados, ou qualquer lógica que dependa do nome de um ativo específico. O julgamento usa só **características** (classe, emissor_segmento, indexador, liquidez, vencimento, tipo de FII etc.). Ramificar por **classe** ou **tipo** é permitido; por **ativo**, nunca.
2. **Regras e limites são dados.** Vivem nas tabelas Delta `gold.regras` e `gold.parametros`. Trocar um limite (ex.: piso de 100% do CDI, ano 2040) é um UPDATE na tabela, sem mexer em código.
3. **O veredito sai só do motor de regras.** Se houver LLM, ele apenas extrai características do texto digitado ou redige a explicação. Nunca decide nem altera o veredito.
4. **Todo dado exibido vem do Databricks em tempo de execução**, via SQL Warehouse (`databricks-sql-connector`). Proibido copiar dados para CSV, SQLite, JSON ou qualquer arquivo/banco dentro do app. Cache em memória só com TTL curto e só se eu autorizar.
5. **Ativo desconhecido ou fora da base nunca gera erro na tela.** Resposta honesta: "não encontrei dados de X; pelas características informadas, a regra diz…".
6. **Segredos** (token Databricks, chave de LLM) só em `.env` / secrets da hospedagem. Nunca commitar. `.env` sempre no `.gitignore`.
7. **Nunca inventar dados.** Se uma fonte falhar (rede, formato mudou, 404), pare e me reporte. CSVs de referência manuais só com fonte documentada e minha aprovação.

## 2. Decisões do projeto (EDITÁVEIS: confirme ou altere antes da Fase 1)

- **Classes:** renda fixa bancária (CDB/LCI/LCA, características extraídas do texto + `ref_emissores`), Tesouro Direto, fundos (CVM), **FII completo** (dados, gráfico, DY). Ação: regras na tabela + reconhecimento do ticker; sem histórico, cai no fallback honesto. Se sobrar tempo, completar ação.
- **Banco grande** = segmento prudencial **S1 a S3** do Banco Central (parâmetro `segmentos_banco_grande`; decisão D56, 15/12/2026).
- **Empresa gigante** (crédito privado) = **empresa listada no Ibovespa com valor de mercado acima de R$ 50 bilhões**.
- **Benchmarks:** CDI (RF pós e fundos RF), IPCA (IPCA+), Ibovespa (ação), IFIX ou ETF proxy documentado (FII).
- **Conflitos entre regras da filosofia:** cada decisão registrada em `docs/decisoes.md`, com a seção do enunciado citada.

## 3. Stack

- Python 3.11. Databricks Free Edition, Unity Catalog: catálogo `arko`, schemas `bronze`, `silver`, `gold`.
- ETL em notebooks formato fonte `.py` na pasta `etl/`, orquestrados por um Job (definição versionada no repo) e um `etl/00_run_all.py` que reconstrói tudo do zero.
- **Notebooks de ETL falham (`raise`) quando uma fonte falha** (rede, HTTP diferente de 200, formato inesperado, arquivo vazio), para o Job terminar em erro, sem deixar nenhuma tabela pela metade; se uma etapa falha, as anteriores já foram regravadas e as seguintes não rodam. Só o notebook de teste de fontes (`etl/_smoke_fontes.py`) pode engolir exceção, porque o papel dele é reportar o status de cada fonte.
- App: Streamlit + `databricks-sql-connector` + plotly.
- Testes: pytest. O motor de regras é Python puro, testável sem Databricks (recebe regras e características como dados).

## 4. Estrutura do repo

```
etl/                 notebooks bronze -> silver -> gold, 00_run_all.py
etl/seeds/           CSVs de referência manuais (com fonte no cabeçalho) e seed de regras
src/engine/          motor de regras (puro, sem I/O)
src/parser/          entrada livre -> dict de características
src/data/            acesso ao Databricks (única camada que faz SQL)
src/analise.py       texto -> parser -> base -> motor (o que o app chama)
app/                 Streamlit
tests/               pytest (motor, parser)
scripts/check_no_hardcode.sh
docs/decisoes.md     decisões e conflitos da filosofia
docs/PROGRESSO.md    log por fase: o que foi feito, evidências, pendências (local, não versionado)
README.md
```

## 5. Contrato do motor de regras

**Características padronizadas** (dict; campos ausentes = `None`): `classe`, `tipo`, `emissor`, `emissor_segmento`, `gestor_segmento` (só fundos), `indexador`, `taxa`, `percentual_cdi`, `vencimento_ano`, `vencido` (bool, calculado fora do motor quando há data completa), `liquidez_dias`, `isento_ir`, `setor`, `tipo_fii`, `n_imoveis`, `n_inquilinos`, `n_regioes`, `pct_cotas_fii` e `fiis_na_carteira` (composição do FII, usados só na mensagem), `historico_anos`, `classe_fundo`, `eh_fic`, `eh_credito_privado` (só fundos, calculado em `src/analise.py` pela denominação, D53), `publico_alvo`, `rentab_vs_cdi_12m`, `fonte_dados` (`base` | `texto`).

**Entradas opcionais do usuário** (a Fase 6 pede na tela; ausentes = `None`, e as regras que dependem delas não disparam): `prazo_objetivo_anos` (0 = reserva de emergência), `perfil_investidor` (ex.: `iniciante`).

**Campos derivados** (calculados pelo motor em `src/engine/derivados.py` antes das regras; o motor recebe `ano_referencia` como argumento e nunca lê o relógio): `anos_ate_vencimento`, `anos_alem_do_objetivo` (`anos_ate_vencimento` − `prazo_objetivo_anos`), `aliquota_ir` (tabela regressiva), `aliquota_ir_suposta` (bool), `percentual_cdi_bruto_equiv` (só isentos).

**Convenções de valor:** texto em minúsculas sem acento (`renda_fixa_bancaria`, `tesouro`, `credito_privado`, `fundo`, `fii`, `acao`, `poupanca`, `estruturado`, `previdencia`, `dolar`; `cdb`, `lci`; `cdi`, `ipca`, `prefixado`, `selic`); a comparação ignora caixa. Percentuais e taxas como fração (`percentual_cdi = 1.10` para 110% do CDI; `rentab_vs_cdi_12m = 0.98`). `liquidez_dias = 0` é D+0 / liquidez diária. `emissor_segmento`: segmento prudencial do BCB (`S1`..`S5`) para bancos, `governo` para Tesouro, `gigante` para empresa gigante.

**`gold.regras`:** `regra_id`, `secao` (ex.: "4.3"), `nome` (ex.: "FGC não é carta branca"), `classe_alvo` (ou `*`), `condicao` (JSON, ver abaixo), `efeito` (`recomenda` | `recomenda_com_condicao` | `nao_recomenda`), `objetivo` (ex.: "reserva de emergência"), `mensagem`, `alternativa`, `prioridade` (menor = mais importante), `ativa`. `mensagem` e `alternativa` aceitam `{campo}` e `{parametro}` (com formato Python, ex.: `{piso_cdi_fundo_rf:.0%}`); valor ausente vira "não informado".

**`condicao`:** `{"todas": [...]}`, `{"alguma": [...]}` ou `{"nao": {...}}`, aninháveis (`{"todas": []}` é verdadeiro: a regra vale para toda a `classe_alvo`). Cada item: `{"campo": "...", "op": "eq|ne|in|nin|gt|gte|lt|lte|is_null|not_null", "valor": ...}` ou `"param": "<chave em gold.parametros>"` no lugar de `valor`. Campo `None` nunca satisfaz comparação (só `is_null`/`not_null` enxergam ausência).

**`gold.parametros`:** `chave`, `valor`, `tipo` (`int` | `float` | `str` | `bool` | `json`), `descricao` (ex.: `piso_cdi_fundo_rf = 1.00`, `ano_max_vencimento = 2040`, `segmentos_banco_grande = ["S1"]`, `tabela_ir_regressiva`).

**Combinação:** `nao_recomenda` > `recomenda_com_condicao` > `recomenda`. A resposta lista **todas** as regras que dispararam (id, seção, nome, efeito, mensagem, alternativa) e, se não recomenda, a `alternativa` da regra `nao_recomenda` de menor prioridade. O `objetivo` vem da regra de menor prioridade, entre as do efeito vencedor, que tem objetivo (nenhum se não recomenda). Sem nenhuma regra disparada: veredito `sem_regra_aplicavel`, nunca um veredito inventado.

**Dado ausente:** nunca gera `recomenda` pleno. Risco de crédito ausente → `nao_recomenda`; dado de caracterização ausente → `recomenda_com_condicao`; a mensagem começa com "Não encontrei dados de X na base". Regra que é síntese (não frase do enunciado) se chama "Regra derivada (seção): …". Textos de regra não têm número fixo que corresponda a parâmetro: usam `{param}`.

**API:** `src.engine.carregar(linhas_regras, linhas_parametros)` -> `(regras, parametros)`: converte, valida e levanta `ConfiguracaoInvalida` com todos os erros (erro de configuração, nunca do usuário). `src.engine.avaliar(caracteristicas, regras, parametros, ano_referencia)` -> `{veredito, objetivo, regras_disparadas, alternativa, caracteristicas, campos_ignorados}`: nunca lança exceção por dado de entrada; campo de tipo errado ou ilegível vira `None` e aparece em `campos_ignorados`.

## 6. Como trabalhar

1. **Uma fase por vez**, conforme `PROMPTS_FASES.md`. Não avance de fase sem meu OK.
2. **Comece cada fase com um plano** (arquivos, tabelas, riscos, como vai validar) e **espere minha aprovação** antes de escrever código.
3. Commits pequenos, mensagens no padrão `feat:`, `fix:`, `docs:`, `test:`.
4. **Ao terminar uma fase:** rode testes e validações e mostre evidências reais (contagem de linhas, amostra de query, saída do pytest); rode `scripts/check_no_hardcode.sh`; atualize `docs/PROGRESSO.md`; me dê um resumo de 5 a 10 linhas explicando o que foi feito e por quê, para eu usar na apresentação.
5. **Ambiguidade no enunciado:** pergunte. Não decida em silêncio.
6. **Erro que não resolver em 2 tentativas:** pare e me explique o problema e as opções.
7. Não altere decisões da seção 2 por conta própria.
