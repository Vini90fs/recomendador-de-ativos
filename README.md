# recomendador-de-ativos

## Credencial do app publicado

O app no Streamlit Community Cloud entra no Databricks com um service principal só dele, por OAuth. As quatro chaves ficam em **Settings > Secrets** do app (nomes em `.env.example`) e nunca no repositório.

- **Permissões no Unity Catalog:** `USE CATALOG` em `arko`, `USE SCHEMA` e `SELECT` só em `arko.gold`. No SQL Warehouse, `Can use`. Entitlement: só Databricks SQL.
- **Escopo do segredo:** `sql` com "Full access". "Restricted query" não funciona com o conector Python (`access_denied` ao abrir a sessão).
- **Validade:** o segredo vence em **31/12/2026**, e o app para de ler a base nesse dia. Para revogar antes, depois da apresentação: Databricks > Settings > Identity and access > Service principals > Manage > o service principal do app > Secrets > apagar o segredo.

## Auditoria

Cada consulta feita no app grava uma linha em `arko.gold.auditoria`: hora, **texto digitado** (até 500 caracteres), características lidas, veredito e regras. A aba Auditoria é pública, então não digite dados pessoais.

- **O que a aba mostra:** só as 100 consultas mais recentes em que um ativo foi identificado, e o número das que ficaram ocultas (texto não entendido ou à espera de escolha). A tabela guarda todas.
- **Limite:** isso reduz o risco de texto impróprio na tela, mas não o elimina. Um CDB com nome de banco inventado conta como ativo identificado e aparece.
- **Criação:** `python scripts/criar_auditoria.py --executar`, uma vez, com a credencial do dono. Não faz parte do ETL, que regrava as tabelas dele inteiras.
- **Escrita do app:** ``GRANT MODIFY ON TABLE arko.gold.auditoria TO `APPLICATION_ID` ``, só nessa tabela. Ela é `delta.appendOnly`, ou seja, recusa UPDATE e DELETE.

## Visão do gráfico de FII

`arko.gold.fii_historico` é uma visão sobre `arko.silver.fii_precos`, para o app ler o preço diário dos FIIs sem ter acesso à silver (D49). Crie uma vez, com a credencial do dono e depois da primeira carga do ETL: `python scripts/criar_visoes.py --executar`. As cargas seguintes aparecem nela sem recriar nada.

## Limitações

- **Cadastro de FIIs da B3:** a lista de fundos, com ticker e CNPJ, vem do serviço usado pela página "Fundos listados" da B3, que não é uma API documentada. Se o formato mudar, a etapa `15_bronze_b3_fundos` falha com uma mensagem que diz o que mudou e onde ajustar, sem gravar nada. O app continua com os dados da última carga boa.

- **Preços e proventos de FII:** vêm do Yahoo Finance, que também não é API oficial. Fundo que não existe lá aparece como "sem histórico de preço". O dividend yield mostrado é sobre o preço de mercado, não sobre a cota patrimonial usada pela CVM.
- **Benchmark de FII:** é um ETF que replica o IFIX, não o próprio índice.
- **Prazo e IR por diferença de anos:** em dezembro de 2026, um título que vence em janeiro de 2028 conta como 2 anos, embora falte pouco mais de 1. A faixa de IR e a entrada no varal seguem essa conta.
- **Ações:** não há dados de ações na base. Código com final de 3 a 8 é tratado como ação pela convenção da B3, sem confirmar que existe, e a resposta avisa isso.
- **Tesouro Selic fora da reserva de emergência:** a seção 4.2 da filosofia lista só dois produtos para a reserva, fundo DI D+0 de instituição grande e CDB de liquidez diária de banco grande. Por isso o Tesouro Selic sai "não recomenda" quando o pedido é para a reserva.
- **Tesouro com vencimento depois do objetivo:** é reprovado pela seção 4.3 (o título é levado até o vencimento), e isso inclui o Tesouro Selic. A exceção de liquidez só vale para renda fixa bancária.

As outras limitações estão no fim de [docs/decisoes.md](docs/decisoes.md).
