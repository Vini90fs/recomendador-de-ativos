# Recomendador de Ativos

Plataforma que responde "vale a pena?" para um ativo digitado em texto livre. Ela descobre o que o ativo é, busca os dados no Databricks e aplica a filosofia de investimento da Arko, escrita como dado em tabelas.

**App:** https://recomendador-ativos-vini.streamlit.app

> Se o app ficou 12 horas sem visita, o Streamlit o põe para dormir: clique em **"Yes, get this app back up!"** e espere um pouco. Com o SQL Warehouse parado, a primeira consulta pode levar cerca de 30 segundos, como a tela avisa; com ele ligado, cada análise leva de 2 a 6 s.

Experimente: `CDB Banco Itaú 100% CDI liquidez diária`, `Tesouro IPCA+ 2045`, `HGLG11`, `fundo Bradesco referenciado DI`, `CDB Banco Pequeno S.A. 130% CDI vencimento 2028`.

## Três garantias

1. **Nenhum julgamento por nome.** Nome, ticker e CNPJ servem só para achar a linha na base. O motor recebe características (classe, segmento do emissor, indexador, vencimento etc.). `scripts/check_no_hardcode.sh` procura nomes de ativos e instituições no código e nas regras.
2. **Regras e limites são dados.** Vivem em `gold.regras` (57) e `gold.parametros` (60).
3. **O veredito sai só do motor.** Não há LLM em nenhuma etapa do app.

## Arquitetura

```mermaid
flowchart LR
  subgraph Fontes públicas
    BCB[Banco Central<br/>SGS e IF.data]
    TES[Tesouro Transparente]
    CVM[CVM<br/>fundos e FIIs]
    B3[B3<br/>fundos listados]
    YH[Yahoo Finance<br/>preços e proventos]
  end
  subgraph DBX[Databricks · Unity Catalog · catálogo arko]
    BR[(bronze<br/>como veio)] --> SI[(silver<br/>tipado e limpo)] --> GO[(gold<br/>pronto para o app)]
    SEED[seeds CSV<br/>regras e parâmetros] --> GO
    GO --- WH[SQL Warehouse]
  end
  BCB & TES & CVM & B3 & YH --> BR
  subgraph APP[App Streamlit]
    UI[Tela] --> PA[Parser<br/>texto em características]
    PA --> MO[Motor de regras<br/>Python puro]
    MO --> UI
  end
  WH -- "SELECT a cada consulta" --> PA
  WH -- "regras e parâmetros" --> MO
  UI -- "INSERT em gold.auditoria" --> WH
```

| Pasta | Conteúdo |
|---|---|
| `etl/` | notebooks por camada (`10` a `17` bronze, `20` a `25` silver, `30` a `40` gold); `lib/` tem as transformações, testadas sem Spark |
| `etl/seeds/` | regras, parâmetros e CSVs de referência, com a fonte no cabeçalho |
| `resources/`, `databricks.yml` | o Job `recomendador-etl` versionado (Databricks Asset Bundle) |
| `src/parser/` | texto livre em características |
| `src/engine/` | motor de regras, sem acesso a dados |
| `src/data/` | única camada do app com SQL |
| `app/` | tela |
| `tests/` | pytest |

O app não guarda cópia nem cache dos dados: cada análise abre uma conexão e lê a gold naquele momento.

## Cobertura por classe

| Classe | De onde vêm os dados | Fundamentos | Gráfico e 12/24/36 meses | Dividend yield |
|---|---|---|---|---|
| CDB, LCI, LCA | texto digitado + segmento do emissor na base | sim | não há base pública | não se aplica |
| Tesouro Direto | base | sim | sim, contra CDI ou IPCA | não se aplica |
| Fundos | base (9.166 fundos) | sim | sim, contra o CDI | não se aplica |
| FII, Fiagro e FI-Infra | base (613 fundos listados) | sim | sim, contra um ETF do IFIX; 470 têm gráfico (dos outros 143, 117 não existem no Yahoo e 26 só têm dias sem negócio) | 331 fundos; nos outros, a tela diz o motivo |
| Ação | só o reconhecimento do código | não | não | não |
| Debênture e outros créditos privados, COE, previdência, dólar | texto digitado | só o que foi digitado | não | não |

Números de fundos e FIIs da carga de 12/12/2026. Ativo fora da base recebe "Não encontrei dados de X na base; pelas características informadas, a regra diz…", nunca um erro.

## Fontes

| Dado | Fonte | Oficial? |
|---|---|---|
| CDI (12), Selic (11), IPCA (433) | [SGS do Banco Central](https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial=01/12/2026&dataFinal=10/12/2026) | sim |
| Segmento prudencial S1 a S5 | [IF.data, API Olinda do BCB](https://olinda.bcb.gov.br/olinda/servico/IFDATA/versao/v1/odata/) | sim |
| Preços e taxas do Tesouro Direto | [Tesouro Transparente](https://www.tesourotransparente.gov.br/ckan/dataset/taxas-dos-titulos-ofertados-pelo-tesouro-direto) | sim |
| Cadastro, prazos de resgate e informe diário de fundos | [CVM, dados abertos](https://dados.cvm.gov.br/dados/FI/) | sim |
| Informes mensal e trimestral de FII | [CVM, dados abertos](https://dados.cvm.gov.br/dados/FII/) | sim |
| Lista de FIIs com ticker e CNPJ | serviço da página "Fundos listados" da B3 | é da B3, mas sem documentação |
| Preços e proventos de FII e do ETF de comparação | Yahoo Finance | **não** |

## Modelo das tabelas

Catálogo `arko`. Os esquemas completos, com tipos e comentários, estão em [`etl/lib/esquemas.py`](etl/lib/esquemas.py), e o comentário de cada tabela aparece no Unity Catalog.

- **bronze:** o dado como veio, quase tudo em texto, com a URL de origem e a hora da ingestão (`bcb_sgs`, `tesouro_precos_taxas`, `cvm_*`, `bcb_instituicoes`, `b3_fundos_listados`, `yahoo_*`).
- **silver:** tipos corretos, sem duplicidade, sem cortes de regra (`indicadores`, `tesouro_precos_taxas`, `fundos_*`, `emissores`, `fii*`).
- **gold:** o que o app lê.

| Tabela gold | Uma linha por | Chave |
|---|---|---|
| `regras`, `parametros` | regra; limite | `regra_id`; `chave` |
| `ref_emissores` | instituição, com segmento e apelidos | `cnpj_raiz` |
| `tesouro_titulos` | título do Tesouro | `titulo`, o nome que o ETL monta com `tipo_titulo` + `vencimento`; o app busca por essas duas colunas |
| `tesouro_historico`, `tesouro_rentabilidade` | título e dia; título e janela | mais `data_base`; mais `janela_meses` |
| `fundos` | fundo ou subclasse | `fundo_id` |
| `fundos_historico`, `fundos_rentabilidade` | fundo e dia; fundo e janela | mais `data`; mais `janela_meses` |
| `fii` | fundo listado, com tipo, diversificação e DY | `ticker` |
| `fii_historico` (visão), `fii_rentabilidade` | FII e pregão; FII e janela | mais `data`; mais `janela_meses` |
| `benchmarks`, `benchmark_rentabilidade` | CDI, Selic e IPCA por data; por janela | `benchmark` + `data`; + `janela_meses` |
| `benchmarks_mercado`, `benchmark_mercado_rentabilidade` | o mesmo, para o ETF do IFIX | idem |
| `ref_termos_busca` | abreviação usada na busca de fundos | `termo` |
| `dq_checks` | checagem de qualidade (OK, AVISO, FALHA) | `tabela` + `checagem` |
| `auditoria` | consulta feita no app (fora do ETL) | `consulta_id` |

**Qualidade:** cada etapa registra checagens em `gold.dq_checks`, como duplicidade, buraco no histórico, cota zerada e salto de preço. Uma FALHA interrompe a etapa antes de gravar a gold, e a versão anterior continua valendo: os sete notebooks da gold (`30` a `40`) chamam `registrar_dq` antes de qualquer gravação, e o teste `test_falha_e_registrada_antes_do_raise` confirma que ela registra a FALHA e levanta o erro.

## Rodar o ETL do zero

Pré-requisitos: Python 3.11, [Databricks CLI](https://docs.databricks.com/dev-tools/cli/) autenticada e um SQL Warehouse. O Databricks Free Edition atende.

```bash
python -m venv .venv
.venv/Scripts/activate              # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                # preencha host, caminho do warehouse e token

databricks bundle deploy                          # envia os notebooks e cria o Job
databricks bundle run etl_recomendador            # 22 tarefas, da bronze à gold
python scripts/criar_visoes.py --executar         # visão do gráfico de FII, depois da 1ª carga
python scripts/criar_auditoria.py --executar      # tabela de auditoria, uma vez
streamlit run app/streamlit_app.py
```

- **O que o Job faz:** a tarefa `setup` cria o catálogo e os schemas, e cada etapa regrava as próprias tabelas inteiras. Na prova, as 47 tabelas foram regravadas sem duplicar nada (veja a evidência abaixo). O notebook `etl/00_run_all.py` executa as mesmas etapas em sequência.
- **Uma etapa só:** `databricks bundle run etl_recomendador --only gold_regras_parametros`.
- **Se uma fonte falhar:** depois de novas tentativas, a etapa termina em erro e as que dependem dela não rodam. Nenhuma tabela fica pela metade.
- **Fora do Job:** a visão `gold.fii_historico` e a tabela `gold.auditoria`. A visão acompanha as cargas seguintes sem ser recriada (veja a evidência abaixo).

### Evidência da reconstrução

A prova roda num catálogo separado, `arko_prova`, para não tocar nas tabelas que o app lê. Esse catálogo foi criado à mão antes do Job. A criação do catálogo pela tarefa `setup` está no código (`etl/01_setup.py`), mas a prova não a exercitou.

**Primeira execução, em 13/12/2026, num catálogo sem tabelas:** as 22 tarefas terminaram com sucesso na primeira tentativa, em 15min29, com os 38 arquivos mensais do informe de fundos da CVM (novembro de 2023 a dezembro de 2026). `gold.dq_checks` ficou com 146 OK, 35 AVISO e 0 FALHA.

**Comparação com `arko`:** das 47 tabelas, 31 saíram idênticas (contagem e checksum, sem as colunas de hora), entre elas todas as de fundos, regras, parâmetros e emissores. As outras 16 incluem a própria `dq_checks` e tabelas que dependem de fontes que andaram entre as duas cargas:

- **Selic (SGS) e Tesouro:** a prova tem um dia a mais (11/12). O CDI parava em 10/12 no `arko` e na primeira carga da prova, porque o de 11/12 ainda não estava no SGS.
- **Yahoo:** recalcula o preço ajustado, acrescentou proventos e corrigiu o volume de alguns fundos. Em `gold.fii`, 19 dos 613 fundos mudaram.

**Segunda execução, em 13/12/2026, às 22h07:** o SGS do Banco Central estava fora do ar, e o Job terminou em erro. 17 tarefas passaram, `bronze_bcb_sgs` falhou e as 4 que dependem dela não rodaram.

- **Falha de fonte:** o SGS respondeu HTTP 503 nas 5 tentativas do ETL. O Databricks repetiu a tarefa, e ela falhou de novo. As 11 tabelas dessas 5 tarefas ficaram intactas, com a carga anterior. Nenhum dado foi estimado para cobrir a falta.
- **Idempotência nesta execução:** as 36 tabelas das tarefas que passaram foram regravadas, e 29 delas saíram idênticas à primeira carga, em contagem e checksum. As outras 7 têm causa conhecida:
  - **6 de preços e benchmark do Yahoo:** a janela de preços do Yahoo, de 37 meses contados do dia da carga, andou um dia, porque o relógio do Databricks, em UTC, já marcava 14/12. Saiu só o pregão de 13/11/2023. Nas datas em comum, preço e volume são iguais; só o preço ajustado variou, no máximo 0,0001% (arredondamento), e as rentabilidades mudaram só na 16ª casa decimal.
  - **`dq_checks`:** os textos trazem contagens e idades em dias. O total não mudou.
- **Visão `fii_historico`:** manteve a data de criação e ficou com 0 linhas de diferença para a silver nova. Passou de 230.505 para 230.309 linhas, pela saída daquele pregão.

**Idempotência das 11 tabelas restantes, em 14/12/2026:** com o SGS de volta, as 5 tarefas que faltaram rodaram duas vezes seguidas, às 13h03 e às 13h16, as duas com sucesso.

```bash
databricks bundle run etl_recomendador --only bronze_bcb_sgs,silver_bcb,gold_benchmarks,gold_tesouro,gold_fundos
```

- **Segunda rodada contra a primeira:** as 11 tabelas foram regravadas e saíram idênticas, em contagem, checksum e comparação linha a linha (sem contar a hora da ingestão).
- **Contra a primeira execução, de 13/12:** 4 idênticas e 7 diferentes, porque o Banco Central publicou o CDI de 11/12 entre uma carga e outra.

**Resultado somado:** as 47 tabelas foram regravadas; 40 saíram idênticas na repetição e 7 mudaram pelas causas explicadas na segunda execução (6 do Yahoo e a `dq_checks`). A prova foi feita em duas etapas, por causa da queda do SGS, e não numa única repetição do Job completo.

**Testes:** `python -m pytest` (970) e `bash scripts/check_no_hardcode.sh`.

## Como uma regra é avaliada

Entrada: `CDB Banco Inter 110% CDI liquidez diária`.

**1. O parser extrai as características.** O emissor é procurado em `gold.ref_emissores`, que devolve o segmento do Banco Central.

```
classe=renda_fixa_bancaria  tipo=cdb  indexador=cdi
percentual_cdi=1.10  liquidez_dias=0  emissor_segmento=S3
```

**2. O motor calcula os campos derivados**, com o ano atual recebido como argumento: só os que os dados permitem. Sem vencimento nem isenção no texto, não há anos até o vencimento nem equivalente bruto.

**3. Cada regra ativa da classe testa a condição.** Esta é a de `R43_FGC_NAO_E_CARTA_BRANCA` em `gold.regras`:

```json
{"todas": [
  {"campo": "emissor_segmento", "op": "not_null"},
  {"campo": "emissor_segmento", "op": "nin", "param": "segmentos_banco_grande"}
]}
```

`segmentos_banco_grande` é uma linha de `gold.parametros` e vale `["S1", "S2", "S3"]`. S3 está na lista, então o `nin` é falso e esta regra **não** dispara; disparam `R42_RESERVA_CDB` (CDB de liquidez diária de banco grande) e `R43_FGC_BANCO_GRANDE`. Campo ausente nunca satisfaz uma comparação.

**4. O motor combina os efeitos:** `nao_recomenda` vence `recomenda_com_condicao`, que vence `recomenda`.

| Regra que disparou | Seção | Efeito |
|---|---|---|
| Reserva: CDB de liquidez diária de banco grande | 4.2 | recomenda com condição |
| O FGC não é carta branca: emissor é banco grande | 4.3 | recomenda |

**5. Resposta: recomenda com condição**, com as duas regras na tela e o objetivo da regra de menor prioridade que tem objetivo: reserva de emergência. A condição: use para a reserva; a rentabilidade só desempata frente a um fundo DI D+0.

Se nenhuma regra dispara, a resposta é "sem regra aplicável", nunca um veredito inventado.

### Mudar um veredito com um UPDATE

Com S1, S2 e S3 na base, o `CDB Banco Inter 110% CDI liquidez diária` sai **recomenda com condição** (reserva de emergência). Para tratar só o S1 como "banco grande":

```sql
UPDATE arko.gold.parametros SET valor = '["S1"]' WHERE chave = 'segmentos_banco_grande';
```

Na consulta seguinte, o mesmo CDB passa a **não recomenda** (`R43_FGC_NAO_E_CARTA_BRANCA`), sem mudar código nem publicar o app. O app lê `gold.regras` e `gold.parametros` a cada análise, sem cache.

- **Permissão:** o UPDATE exige escrita em `gold.parametros`. Quem tem só leitura não consegue rodá-lo; nesse caso, a mudança é demonstrada na apresentação.
- **Alcance:** a tabela é a mesma que o app lê, então o UPDATE vale para todos, inclusive no app publicado, até a próxima carga ou até o valor ser restaurado.
- **Para voltar:** o mesmo UPDATE, com `'["S1", "S2", "S3"]'`.

**O UPDATE só dura até a próxima carga**, que regrava a tabela a partir do CSV. A mudança permanente é editar `etl/seeds/parametros.csv` (ou `regras.csv`), fazer `databricks bundle deploy` e rodar a tarefa `gold_regras_parametros`. Ela valida tudo com o próprio motor antes de gravar.

## Decisões

Todas estão em [docs/decisoes.md](docs/decisoes.md), com a seção da filosofia, a alternativa descartada e o motivo. As principais:

- **Banco grande** são os segmentos prudenciais **S1 a S3** do Banco Central (D56). É uma simplificação: o app não tem o porte do grupo do emissor. O Inter e o BNP Paribas, S3, contam como grandes por orientação da Arko; a mesma regra inclui as demais instituições S2 e S3.
- **Empresa gigante** é a listada no Ibovespa com valor de mercado acima de R$ 50 bilhões. O critério está definido, mas falta a tabela de empresas (veja "O que ficou de fora").
- **Fundo DI para a reserva × piso de 100% do CDI (D1):** a regra específica vence. Fundo DI D+0 de instituição grande serve para a reserva mesmo rendendo menos que o CDI, mas só a partir de 90% do CDI em 12 meses (`piso_cdi_fundo_di_reserva`, D56); abaixo disso cai no piso de 100% e é reprovado.
- **FIC de renda fixa × fundo de fundos (D22):** a 4.4 exclui fundo de fundos, mas a maioria dos fundos DI que a 4.2 pede é FIC. FIC de renda fixa é aceito, sempre com condição; FIC de outra classe é reprovado.
- **Reserva só aceita os dois produtos da 4.2 (D9):** por isso o Tesouro Selic sai "não recomenda" quando o pedido é para a reserva.
- **Título que vence depois do objetivo é reprovado (D29):** a filosofia manda levar até o vencimento. Vale também para o Tesouro Selic.
- **Dado ausente nunca gera "recomenda" pleno (D10).**
- **Na dúvida, o parser pergunta (D47):** nome parecido vira lista para escolher, nunca palpite.

## O que ficou de fora e por quê

- **Fundamentos e histórico de ações:** a prioridade foi completar FII. O código é reconhecido pela convenção da B3, sem confirmar que existe, e a resposta diz que não há dados. Quando a resposta não reprova a ação, a tela também avisa que os três filtros da 4.6 não são avaliados. O enunciado não dá cortes para esses filtros, então trazer os dados não mudaria o veredito (D54). O caminho futuro é usar as demonstrações (DFP e ITR) da CVM para os fundamentos e o formulário cadastral (FCA) para ligar o código de negociação ao CNPJ.
- **Exceção da seção 4.4** (fundo para valor pequeno, ou ativo que pessoa física não compra direto, como FIDC): o app não pergunta o valor a investir, e FIDC não está no informe diário da CVM. No fundo de ações, o valor pequeno aparece como condição da resposta (D52).
- **Porte de empresas para crédito privado:** sem essa tabela, toda debênture sai "não recomenda" por falta de dados do emissor.
- **Regras de carteira** (70/30, 40/40/20, 50% em tijolo): o app avalia um ativo por vez, então elas aparecem no texto da condição.
- **Agendamento do Job:** roda sob demanda.
- **Cache:** nenhum, para a tela sempre mostrar o que está no Databricks. O custo é a espera citada no início.

## Limitações

- **SGS do Banco Central:** oscilou em 12/12/2026, com HTTP 502 e 503 e uma página de erro com status 200. Em 13/12, o IPCA devolveu página de erro numa checagem mais cedo; depois, o SGS respondeu normalmente no começo da noite e voltou a dar HTTP 503 depois das 22h. Em 14/12, no começo da tarde, respondeu normalmente. O ETL faz até 5 tentativas e, se não der, para.
- **Yahoo e B3:** nenhum dos dois serviços tem documentação oficial. Se o formato mudar, a etapa falha com mensagem clara e o app segue com a última carga boa. 117 dos 613 fundos listados não existem no Yahoo.
- **Benchmark de FII:** é um ETF que replica o IFIX, não o próprio índice.
- **Inquilinos e regiões de FII são aproximações:** a CVM dá uma linha por locatário de cada imóvel, sem o nome. Vários fundos entregam essa parte em branco: dos 192 FIIs de tijolo, 76 estão sem número de inquilinos e recebem no máximo "recomenda com condição".
- **Dividend yield** é sobre o preço de mercado e inclui amortizações e pagamentos extraordinários. Acima de 20%, a tela avisa.
- **Prazo e IR por diferença de anos:** em dezembro de 2026, um título que vence em janeiro de 2028 conta como 2 anos.
- **Renda+ e Educa+:** a base usa o ano do último pagamento, não o do nome comercial. `Renda+ 2050` abre uma lista de títulos para escolher.

As demais estão no fim de [docs/decisoes.md](docs/decisoes.md). As limitações aceitas na auditoria final estão na D57.

### Onde o app decide diferente do texto do enunciado, e por quê

Os motivos completos estão em [docs/decisoes.md](docs/decisoes.md), nos trechos citados em cada item.

- **Tesouro Selic no varal de vencimentos:** o enunciado diz que pós-fixado entra por CDB de banco grande (4.3). O app também recomenda o Tesouro Selic que se encaixa no varal, porque leu essa frase como um limite para títulos de banco, não como proibição do Tesouro Selic ("Decisões de implementação").
- **Liquidez de fundo para 2 anos ou mais:** o enunciado fala em D+30 ou mais (4.4). O app leu isso como permissão, não como exigência: um fundo que paga antes não é reprovado por isso. Em fundo de renda fixa, quando a pessoa informa esse prazo, a resposta pede para comparar com renda fixa direta ("Decisões de implementação" e D11).
- **Um vencimento por ano, nunca tudo travado por 10 anos:** é uma regra sobre a carteira inteira (4.3), e o app avalia um ativo por vez. Por isso ela aparece só como orientação no texto da regra do varal e não muda o veredito ("Decisões de implementação").
- **Fundo de ações comparado só com o CDI:** o enunciado pede a comparação conforme a classe e cita o Ibovespa (2.1). O app usa o CDI para todos os fundos, porque a série do Ibovespa não está na base (D25 e D26).
- **Fundo de crédito privado:** o enunciado só aceita crédito privado de empresa gigante (4.3), mas fala do título, não do fundo. O app aplica a mesma regra, por analogia, ao fundo cuja denominação informa crédito privado e responde "não recomenda", porque não tem os emissores da carteira. O limite é o nome: um fundo com crédito na carteira, mas sem esse termo na denominação, não é pego (D53).

## Próximos passos

Além dos caminhos citados em "O que ficou de fora e por quê":

- **Recuperação judicial em ações:** o app não verifica se a empresa está em recuperação judicial. O próximo passo é trazer essa situação de uma fonte pública, ligada ao código pelo CNPJ, e criar a regra em `gold.regras`.
- **Ibovespa como referência de ações:** hoje ação não tem gráfico, e a série do Ibovespa não está na base. Junto com o histórico de ações, o próximo passo é carregá-la e usá-la também nos fundos de ações. FII já é comparado a um ETF do IFIX.
- **Base de CRA, CRI e debêntures incentivadas:** o app já os reconhece no texto e trata como isentos, mas só conhece o que foi digitado. O próximo passo é achar uma fonte pública com emissor, vencimento, indexador e preço desses papéis.

## Auditoria

Cada consulta grava uma linha em `gold.auditoria`: hora, **texto digitado** (até 500 caracteres), características, veredito e regras. A aba Auditoria é **pública**, então não digite dados pessoais.

- **O que a aba mostra (D51):** as 100 consultas mais recentes em que um ativo foi identificado e o número das ocultas. A tabela guarda todas. Isso reduz o risco de texto impróprio na tela, mas não o elimina.
- **Só acrescenta:** a tabela é `delta.appendOnly` e recusa UPDATE e DELETE.

## Hospedagem do app

O app roda no Streamlit Community Cloud, ligado a este repositório.

| Configuração | Valor |
|---|---|
| Repositório | `Vini90fs/recomendador-de-ativos` |
| Branch | `main` |
| Arquivo principal | `app/streamlit_app.py` |
| Python | 3.11 |
| Chaves em Secrets | `DATABRICKS_SERVER_HOSTNAME`, `DATABRICKS_HTTP_PATH`, `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET` |

## Credencial do app

O app entra no Databricks com um service principal só dele, por OAuth. As chaves ficam em **Settings > Secrets** do Streamlit (nomes em `.env.example`), nunca no repositório.

- **Permissões:** `USE CATALOG` em `arko`, `USE SCHEMA` e `SELECT` só em `arko.gold`, `MODIFY` só em `arko.gold.auditoria` e `Can use` no warehouse.
- **Escopo do segredo:** `sql`. A opção "Restricted query" não funciona com o conector Python.
- **Validade:** o segredo vence em **31/12/2026**, e o app para de ler a base nesse dia.
- **Como revogar antes:** Databricks > Settings > Identity and access > Service principals > Manage > service principal do app > Secrets > apagar o segredo.

**Depois de um push que mude `src/`:** no Streamlit, Manage app > ⋮ > Reboot app, porque ele pode manter módulos antigos em memória.
