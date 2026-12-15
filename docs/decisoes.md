# Decisões e conflitos da filosofia

Cada decisão cita a seção do enunciado, a alternativa descartada e o motivo.
As regras citadas estão em `etl/seeds/regras.csv` (viram `gold.regras`) e os limites
em `etl/seeds/parametros.csv` (viram `gold.parametros`).

## Fase 1: motor de regras (11/12/2026, aprovadas pelo usuário)

### D1. Fundo DI D+0 para a reserva × piso de 100% do CDI (4.2 × 4.4) — conflito
- **Conflito:** a 4.2 aceita fundo DI D+0 de instituição grande para a reserva. A 4.4 reprova fundo de renda fixa que entrega 100% do CDI ou menos, e quase todo fundo DI rende abaixo de 100% depois da taxa.
- **Decisão:** a regra específica vence a geral. Fundo DI D+0 de instituição grande vale para a reserva (`R42_RESERVA_FUNDO_DI`) mesmo abaixo do CDI. O piso (`R44_PISO_CDI`) vale para os outros fundos de renda fixa e para fundos DI que não sejam D+0 de instituição grande (condição `nao` sobre o caso da reserva).
- **Descartada:** aplicar o piso a todos os fundos DI. **Motivo:** a 4.2 nunca se aplicaria na prática e a reserva só poderia ser feita por CDB, contrariando o texto.
- **Revisada em 15/12/2026 (D56):** a isenção vale só para fundo DI D+0 de instituição grande que rende pelo menos `piso_cdi_fundo_di_reserva` (0,90) do CDI em 12 meses. Abaixo disso o fundo cai no piso de 100% e é reprovado. Rentabilidade ausente não reprova: o fundo segue com a condição de `R44_FUNDO_SEM_DADOS`.

### D2. CDB de liquidez diária de banco grande: recomenda com condição (4.2)
- **Decisão:** `recomenda_com_condicao`, seguindo o exemplo da seção 5 do enunciado. A condição é "use para a reserva; a rentabilidade só desempata". O mesmo vale para o fundo DI D+0 (D1), por coerência.
- **Descartada:** `recomenda` simples. **Motivo:** contradiria o exemplo do enunciado.

### D3. CDB/LCI/LCA prefixado ou IPCA+ de banco grande (4.3)
- **Decisão:** `nao_recomenda` (`R43_PRE_IPCA_VIA_TESOURO`). A alternativa é o Tesouro equivalente ou um CDB pós de banco grande.
- **Descartada:** `recomenda_com_condicao`. **Motivo:** o texto diz que prefixado e IPCA+ "entram por Tesouro", que é prescritivo.

### D4. Renda variável e prazo do objetivo (4.1)
- **Decisão:** bloqueia todo objetivo com `prazo_objetivo_anos ≤ 5` (`prazo_max_bloqueio_rv_anos`), incluindo os menores que 1 ano.
- **Descartada:** bloquear só de 1 a 5 anos. **Motivo:** um prazo menor que 1 ano é ainda mais curto. Deixá-lo de fora permitiria renda variável justamente onde ela é menos adequada.

### D5. "Quem está começando fica só em renda fixa" (4.1)
- **Decisão:** novo campo de entrada opcional `perfil_investidor`. `R41_INICIANTE_SO_RF` só dispara quando o perfil informado está em `perfis_somente_rf`.
- **Descartada:** ignorar a regra por ser de perfil, não de ativo. **Motivo:** ela é explícita na filosofia, e a Fase 6 vai pedir o perfil na tela.

### D6. Limites que o enunciado não quantifica
| Texto do enunciado | Parâmetro | Valor | Motivo |
|---|---|---|---|
| "histórico longo" (4.4) | `historico_min_anos_fundo` | 5 | Cobre o gráfico de 36 meses com folga e mais de um ciclo de juros |
| "vários imóveis, inquilinos, regiões" (4.5) | `fii_min_imoveis`, `fii_min_inquilinos`, `fii_min_regioes` | 5, 5, 3 | "Vários" > um punhado; 3 estados já é diversificação regional |
| "inquilino único" (4.5) | `fii_max_inquilinos_unico` | 1 | Literal |
| "alguns dias" de liquidez (4.4) | `liquidez_max_objetivo_com_data_dias` | 5 | Uma semana útil |
| "D+0" (4.2, 4.4) | `liquidez_max_reserva_dias` | 0 | Literal |

- **Descartada:** valores mais frouxos (ex.: histórico de 3 anos). **Motivo:** a filosofia é conservadora. Todos os valores são parâmetros e mudam com um UPDATE.

### D7. Extensão do contrato do motor
- **Decisão:** a seção 5 do CLAUDE.md ganhou:
  - as entradas opcionais `prazo_objetivo_anos` (0 = reserva) e `perfil_investidor`;
  - os campos derivados `anos_ate_vencimento`, `aliquota_ir`, `aliquota_ir_suposta` e `percentual_cdi_bruto_equiv`;
  - o combinador `nao`;
  - `ano_referencia` como argumento do motor.
- **Descartada:** regras com o ano fixo, por exemplo "vencimento ≥ 2028" para o varal. **Motivo:** viraria dado errado na virada do ano. Com o ano como argumento, o motor continua puro e testável.

### D8. Equivalente bruto de isento sem vencimento (4.3)
- **Decisão:** usa `aliquota_ir_padrao_sem_vencimento = 0,15`, a faixa mais baixa, e marca `aliquota_ir_suposta = true` na mensagem.
- **Descartada:** usar 22,5% ou não calcular. **Motivo:** 15% dá o menor equivalente bruto, ou seja, a comparação mais conservadora contra o isento. Não calcular tiraria a informação da tela.

## Correções da revisão da Fase 1 (11/12/2026)

### D9. Reserva de emergência só aceita os dois produtos da 4.2 (P14)
- **Decisão:** quando o objetivo é a reserva (`prazo_objetivo_anos = prazo_reserva_anos`), `R42_RESERVA_SO_PRODUTOS_ACEITOS` dá "não recomenda" para tudo que não seja (a) CDB de liquidez diária de banco grande ou (b) fundo DI D+0 de instituição grande, com a alternativa da reserva. Isso inclui CDB sem liquidez diária, CDB de liquidez desconhecida, fundo de renda fixa que não é DI e renda variável.
- **Caso do Tesouro (inclusive Tesouro Selic):** pedido para a reserva, recebe "não recomenda". A 4.2 lista só os dois produtos acima. Fora da reserva, o Tesouro continua no varal (`R43_VARAL`).
- **Tesouro Selic, confirmado pelo usuário em 13/12/2026:**
  1. Não entra na reserva de emergência, porque a 4.2 lista só fundo DI D+0 de instituição grande e CDB de liquidez diária de banco grande.
  2. Para outros objetivos, Tesouro com vencimento depois do objetivo é reprovado pela 4.3 (o título é levado até o vencimento), e isso inclui o Selic. A exceção de liquidez só vale para renda fixa bancária (D29).
- **Descartada:** aceitar o Tesouro Selic na reserva por ser título de governo. **Motivo:** a 4.2 fecha a lista ("fica em fundo DI … ou em CDB …"), e ampliar seria decidir pela casa.

### D10. Dado ausente (P7)
- **Critério, mantido e agora explícito:**
  - dado ausente nunca gera "recomenda" pleno;
  - **risco de crédito ausente** (segmento do emissor bancário, porte do emissor de crédito privado ou, desde a D53, emissores da carteira de um fundo de crédito privado) dá "não recomenda";
  - **dado de caracterização ausente** (vencimento, indexador, taxa de isento, rentabilidade ou histórico de fundo, diversificação de FII) dá "recomenda com condição";
  - a mensagem sempre começa com "Não encontrei dados de X na base".
- **Regras derivadas que aplicam o critério:** `R43_FGC_EMISSOR_SEM_DADOS`, `R43_CREDITO_PRIVADO_SEM_DADOS`, `R43_VENCIMENTO_AUSENTE`, `R43_INDEXADOR_AUSENTE`, `R43_ISENTO_SEM_TAXA`, `R44_FUNDO_SEM_DADOS`, `R45_DIVERSIFICACAO_NAO_VERIFICADA`, `R44_FUNDO_CREDITO_PRIVADO` (D53).
- **Garantia:** dois testes de integridade dos seeds. Toda regra com `is_null` na condição tem mensagem "Não encontrei dados…" e nunca tem efeito `recomenda`.
- **Descartada:** tratar todo dado ausente como "não recomenda". **Motivo:** isso puniria ativos bons só porque o ETL ou o texto não trouxeram um campo descritivo. O risco de crédito é a exceção, porque a 4.3 só aceita emissor comprovadamente grande.
- **Lacunas encontradas ao aplicar o critério:** antes desta correção, um CDB sem indexador e um isento sem taxa saíam "recomenda" pleno, e um título sem vencimento caía em "sem regra aplicável". Os três agora dão "recomenda com condição".

## Decisões de implementação (consequências do contrato; aprovadas pelo usuário em 11/12/2026)

- **Emissor fora da base = não recomenda:** desde D10, isso fica numa regra própria, `R43_FGC_EMISSOR_SEM_DADOS`, com a mensagem "Não encontrei dados do emissor…". `R43_FGC_NAO_E_CARTA_BRANCA` passou a disparar só quando o segmento é conhecido e não é de banco grande. O mesmo vale para crédito privado (`R43_CREDITO_PRIVADO_SEM_DADOS`) e, pela denominação, para fundo de crédito privado (`R44_FUNDO_CREDITO_PRIVADO`, D53).
- **Prazo do IR por ano:** `prazo_dias = anos_ate_vencimento × 365`, porque a entrada costuma trazer só o ano. Um título que vence no ano seguinte cai na faixa de 17,5%.
- **Equivalente bruto só para isentos com `percentual_cdi`.** Isentos prefixados ou IPCA+ já são barrados por D3 quando são bancários, e a função `equivalente_bruto` aceita qualquer taxa se a Fase 5 precisar.
- **Regras de carteira** (ordem de alocação 4.1, 70/30 4.1, 40/40/20 4.3, um vencimento por ano 4.3, levar ao vencimento 4.3, ≥ 50% em tijolo 4.5): o motor avalia um ativo, não uma carteira. Por isso elas entram como texto da condição ou da mensagem nas regras da classe (`R43_VARAL`, `R43_IPCA_LONGO_PRAZO`, `R45_MINIMO_TIJOLO`, `R46_FILTROS_ACAO`), não como bloqueio.
- **FII de papel e de infraestrutura** recomendam com condição (≥ 50% em tijolo na carteira). O multi-multi-multi é aplicado só a FII de tijolo. FII híbrido ou sem tipo recebe condição desde a D30 *(antes caía em `sem_regra_aplicavel`)*.
- **Ação sempre recomenda com condição** (`R46_FILTROS_ACAO`). Os três filtros (qualidade do ativo, da gestão e preço) não têm limite numérico no enunciado. Inventar um P/L ou ROE de corte seria decidir por conta própria.
- **Tesouro Selic** entra no varal como qualquer título público. A frase "pós entra por CDB" foi lida como restrição a títulos bancários (D3), não como proibição do Tesouro Selic.
- **Escada de liquidez (4.4):** para prazo a partir de `varal_min_anos`, nenhuma liquidez é barrada. "Menos liquidez" é permissão, não exigência. Nesse caso a regra que se aplica é "prefere-se renda fixa direta" (`R44_PREFERE_RF_DIRETA`).

### D11. Objetivo do fundo de renda fixa (P9, P10)
- **Decisão:**
  - `R44_FUNDO_RF_ACIMA_DO_PISO` deixou de ter objetivo próprio (o anterior, "objetivos com data", fui eu que escolhi).
  - Com `prazo_objetivo_anos ≥ varal_min_anos`, `R44_PREFERE_RF_DIRETA` (prioridade 49, antes da 50 do fundo acima do piso) define o objetivo como "varal de vencimentos", com a condição de preferir renda fixa direta.
  - Sem prazo informado, o objetivo vem da escada de liquidez da 4.4: até `liquidez_max_objetivo_com_data_dias` dá "objetivos com data" (`R44_ESCADA_LIQUIDEZ_CURTA`); acima disso dá "varal de vencimentos" (`R44_ESCADA_LIQUIDEZ_LONGA`).
  - Quando o prazo é informado, ele manda: um fundo D+2 pedido para 4 anos sai com objetivo "varal".
- **Descartada:** fundo sem objetivo quando não há prazo. **Motivo:** o enunciado pede objetivo em toda resposta, e a escada de liquidez é o critério que a própria 4.4 dá.
- **Ponto aberto:** entre D+6 e D+29 a escada do enunciado não fala nada. Tratei como prazo longo (passa de "alguns dias"). O texto da regra cita a referência de D+30 (`liquidez_referencia_longo_prazo_dias`).

### D12. Entrada ilegível e configuração inválida (P5, P6)
- **Entrada:** `src/engine/entrada.py` confere o tipo de cada campo do contrato.
  - **Número escrito como texto é aceito e convertido** (`"2029"`, `" 2029 "`, `"0.9"`, `"1,1"`; a vírgula é tratada como decimal quando não há ponto). *Alterado em 11/12 a pedido do usuário:* a primeira versão descartava todo texto, e foi descartada porque perdia dado legível vindo do parser ou do usuário.
  - **Vira ausente:** texto que não é número (`"vinte e nove"`, `"110%"`, `"1.234,5"`), NaN ou infinito, inteiro com casa decimal (`"2029.5"` em `vencimento_ano`), booleano em campo numérico e não-booleano em `isento_ir`. A resposta lista esses campos em `campos_ignorados`, e o motor nunca lança exceção por dado de entrada.
- **Configuração:** `carregar()` converte e valida `gold.regras` e `gold.parametros` e levanta `ConfiguracaoInvalida` com a lista de erros. Ele confere: JSON da condição, prioridade inteira, `ativa` booleana, efeito válido, operador conhecido, parâmetro citado existente, `in`/`nin` com lista, alternativa obrigatória em `nao_recomenda` e os parâmetros que o próprio motor usa (tabela de IR com uma única faixa final, `dias_por_ano`, alíquota padrão). Os erros de conversão aparecem antes da validação semântica.
- **Descartada:** validar a cada `avaliar()`. **Motivo:** a configuração é carregada uma vez. Erro de configuração precisa parar a carga, e não aparecer como resposta para um ativo.

### D13. Textos das regras (P1, P2, P3, P8)
- Nenhum nome, mensagem, alternativa ou objetivo de regra tem número que corresponda a um parâmetro. Números aparecem só via `{param}`. As exceções são as referências de seção ("4.3") e a janela fixa "12 meses" do campo `rentab_vs_cdi_12m`.
- Parâmetros novos: `alocacao_rf_pos`, `alocacao_rf_ipca`, `alocacao_rf_pre` (40/40/20) e `liquidez_referencia_longo_prazo_dias` (30, usado só no texto).
- Mensagens afirmam só o que vem dos dados ou dos parâmetros. Exemplo: a mensagem do FGC não diz mais "taxa acima do mercado reflete o risco".
- Garantia por teste: não há número fixo nos textos, e todo `{placeholder}` existe como parâmetro ou campo.

### D14. Regras derivadas (P11, P12, P13)
- Regra que é síntese minha, e não frase do enunciado, tem nome "Regra derivada (seção): …". A lista completa é conferida por teste.

## Fora desta fase

- **Exceção da 4.4** ("fundo só é melhor que o ativo direto para valor financeiro pequeno ou ativo que pessoa física não compra direto, ex.: FIDC"): não implementada como bloqueio. O motor não recebe o valor a investir, e não há classe FIDC tratada. No fundo de ações, o valor pequeno aparece como condição no texto da regra (D52). Fundo de renda fixa para prazo de 2 anos ou mais recebe só a condição de comparar com renda fixa direta (`R44_PREFERE_RF_DIRETA`).
- **Previdência e dólar (4.1, ordem de alocação):** ficaram sem regra na Fase 1. Desde a Fase 5, cada uma tem a sua, sempre com condição: `R41_PREVIDENCIA` e `R41_DOLAR` (D46).
- **Filtros quantitativos de ação (4.6):** ver acima.

## Fase 2: ETL macro e Tesouro (11/12/2026, aprovadas pelo usuário)

### D15. CSV dos seeds × UPDATE em `gold.regras` / `gold.parametros`
- **Decisão:** `etl/seeds/regras.csv` e `etl/seeds/parametros.csv` são a fonte de verdade. A cada execução, o ETL valida os CSVs com `src.engine.carregar()` e regrava as duas tabelas inteiras.
- **Consequência:** um `UPDATE` feito direto na tabela (por exemplo, numa demonstração) vale até a próxima execução do ETL. Para a mudança ser permanente, altera-se o CSV e roda-se o ETL. Em nenhum dos dois casos é preciso mexer em código.
- **Descartada:** `MERGE` que só insere chaves novas, em que a tabela vence o CSV. **Motivo:** teria duas fontes de verdade, e o repositório deixaria de reproduzir o estado do banco.

### D16. Início do histórico: 2016-01-01
- **Decisão:** as séries do SGS são baixadas a partir de 2016-01-01. A data é o parâmetro `data_inicio` do Job e pode ser trocada sem mexer em código. O SGS aceita no máximo 10 anos por consulta em série diária, então o download é feito em janelas.
- **Motivo:** cobre os 36 meses do gráfico e, na Fase 3, os 5 anos de histórico mínimo de fundo (`historico_min_anos_fundo`), com folga.
- O CSV do Tesouro vem inteiro (desde 2004) e fica inteiro na bronze e na silver. A gold de histórico também começa em `data_inicio`.

### D17. Rentabilidade de títulos com juros semestrais
- **Decisão:** em `gold.tesouro_rentabilidade`, a rentabilidade de 12, 24 e 36 meses fica `null` para títulos que pagam cupom (`paga_cupom = true` em `etl/seeds/ref_tesouro_tipos.csv`). Também fica `null` quando não há histórico na janela.
- **Motivo:** o PU cai a cada cupom pago. A variação do PU sem os cupons subestimaria a rentabilidade, e reinvestir os cupons exigiria a agenda de pagamentos, que não temos.
- O histórico de taxa e PU desses títulos continua em `gold.tesouro_historico`, para o app desenhar o gráfico da taxa. Taxa, vencimento e indexador continuam em `gold.tesouro_titulos`.

### D18. Checagens de qualidade: FALHA trava a gold
- **Decisão:** cada notebook grava o resultado das suas checagens em `gold.dq_checks`, com resultado `OK`, `AVISO` ou `FALHA`, e mantém só a última execução de cada tabela. Se houver `FALHA`, o notebook dá `raise` **depois** de gravar as checagens e **antes** de gravar a tabela gold. O Job termina em erro e a gold anterior fica intacta.
- **FALHA:**
  - tabela vazia; chave duplicada na silver ou na gold;
  - CDI ou Selic ≤ 0; índice acumulado ≤ 0 em `gold.benchmarks`; PU base ≤ 0 em `gold.tesouro_historico`;
  - título sem indexador; nenhum título ativo na última `data_base`;
  - rentabilidade nula sem motivo (em `gold.benchmark_rentabilidade`, qualquer nulo); título com benchmark indicado e sem a rentabilidade dele.
- **AVISO:**
  - duplicata na bronze, que é removida na silver;
  - buraco no histórico acima do limite, no conjunto das datas e por título;
  - série que começa depois de `data_inicio` além da tolerância (5 dias na diária, 31 na mensal);
  - IPCA negativo, porque deflação acontece de verdade, e IPCA igual a zero;
  - taxa do Tesouro negativa.
  - PU base ≤ 0 na silver. *Ajuste na implementação:* o CSV do Tesouro tem 29 linhas com PU base = 0, todas de 2010, anteriores a `data_inicio`. A silver guarda o arquivo inteiro e registra AVISO; a gold, que começa em `data_inicio`, exige PU > 0 (FALHA);
  - série sem dado novo há mais de 10 dias (CDI, Selic e Tesouro) ou 75 dias (IPCA);
  - `gold.tesouro_rentabilidade` toda nula, mesmo com motivo.
- **`raise` antes das checagens:** janela do SGS sem nenhum dado; seed do Tesouro com campo obrigatório vazio; benchmark do seed sem série em `gold.benchmarks`.
- **Tolerância no início da janela de rentabilidade** *(aprovada pelo usuário em 12/12/2026)*: o ponto usado pode estar no máximo 5 dias corridos antes do início pedido em série diária e 31 em mensal. Acima desse limite, a rentabilidade fica null com `motivo_nulo = buraco_no_inicio_da_janela`. **Motivo:** sem limite, um buraco faria "12 meses" cobrir um período maior.
- **Não é erro:** `pu_compra = 0` no Tesouro, que significa título fora de oferta (`em_oferta = false`). `taxa_compra = 0` com `pu_compra > 0` é título à venda: acontece no Tesouro Selic, cuja taxa é o ágio sobre a Selic. *(Corrigido em 12/12/2026: antes, taxa zero também contava como fora de oferta.)*
- **Limites das checagens** (dias sem dado, atraso, tolerância) ficam em `etl/lib/dq.py`. São configuração do ETL, não regra da filosofia, por isso não vão para `gold.parametros`.

### D19. Referência dos tipos de título do Tesouro (`etl/seeds/ref_tesouro_tipos.csv`)
- **Decisão:** o mapeamento tipo de título → `indexador`, `paga_cupom`, `benchmark`, `classe`, `emissor_segmento` e `isento_ir` fica num seed com a fonte no cabeçalho. O ETL nunca decide por título, só por tipo. Um tipo novo no CSV do Tesouro faz o ETL falhar (regra 7).
- **Educa+ e Renda+:** `paga_cupom = true`, por conservadorismo. Pagam renda mensal depois da data de conversão, e o PU deixa de medir rentabilidade. A rentabilidade fica null, como em D17. *(Decisão do Claude Code, aprovada pelo usuário em 11/12/2026.)*
- **Prefixado comparado ao CDI.** A seção 2 do CLAUDE.md não define o benchmark do prefixado; o CDI é o custo de oportunidade do pós-fixado. IGPM+ fica sem benchmark, porque o IGP-M não é carregado. *(Decisão do Claude Code, aprovada pelo usuário em 11/12/2026.)*
- **`liquidez_dias` do Tesouro não foi incluído.** Não encontrei fonte verificável (o site do Tesouro Direto respondeu 403 ao acesso automatizado), e a regra 7 proíbe inventar. O campo fica ausente. Nenhuma regra atual de Tesouro depende dele (a reserva aceita só os dois produtos da 4.2, D9; o objetivo mais curto que o vencimento reprova o Tesouro com ou sem esse dado, D29).
- **Nome do título** = tipo + ano de vencimento do CSV (ex.: "Tesouro IPCA+ 2035"). Se o mesmo tipo tiver dois vencimentos no mesmo ano, o nome leva a data completa. **Limitação:** para Renda+ e Educa+, o ano do CSV é o do último pagamento, não o ano do nome comercial (Renda+ "2065" aparece como 2084).
- **`rentabilidade` de benchmark:** a janela termina no último dado da série. Para o IPCA, que é mensal, isso dá meses cheios (o último IPCA publicado), não a data exata do título.

### D20. Novas tentativas quando uma fonte oscila (12/12/2026, aprovada pelo usuário)
- **Decisão:** `etl/lib/fontes.py` tenta até 5 vezes, com esperas de 10, 20, 40 e 80 segundos, em erro de rede, HTTP 5xx ou página de erro com status 200 (corpo que começa com `<`, ignorando BOM e espaços; nem o JSON do SGS nem o CSV do Tesouro começam assim). Vale para todas as fontes que usam `baixar()`. HTTP 4xx e resposta vazia falham na hora.
- **Motivo:** em 12/12/2026 o SGS do Banco Central oscilou entre 200, 502 e 503, e também respondeu página de erro em HTML com status 200. O Job falhou na etapa do SGS com as 2 tentativas e 10 segundos de espera que havia.
- **Corrigido em 12/12/2026:** a primeira versão só reconhecia corpo iniciado por `<html` ou `<!DOCTYPE html>`. O SGS respondeu XHTML iniciado por `<?xml ...?>`, que passou pelo detector e foi recusado pelo `parse_sgs` sem usar as tentativas restantes (run 239975313871368).
- **Limite:** cada chamada tem prazo total de 300 segundos, somando requisições e esperas. Depois dele, nenhuma tentativa nova começa, e o timeout da última encolhe para caber no prazo.
- **Regra 7 mantida:** se todas as tentativas falharem, `baixar()` levanta `FonteIndisponivel`, o Job termina em erro e nada é gravado por aquela etapa. A repetição de tarefa do Job não mudou.
- **Descartadas:** (a) usar o último dado gravado quando a fonte falha, porque esconderia dado velho; (b) trocar a fonte de CDI, Selic e IPCA, porque exigiria validar outra fonte a 3 dias do prazo.
- **Limitação:** resolve oscilação curta. Com o SGS fora do ar por vários minutos, o Job falha e precisa ser rodado de novo; a gold anterior continua disponível para o app.
- O SGS também responde HTML com status 200 quando a janela pedida não tem nenhum dado. Esse caso falha do mesmo jeito, só que depois das 5 tentativas.

## Fase 3: ETL de fundos (12/12/2026)

D21 a D24 foram aprovadas pelo usuário no plano da fase. D25 e D26 são escolhas de implementação. D27 foi aprovada em 12/12/2026 e implementada na Fase 4 (D36).

### D21. Quais fundos entram na base
- **Decisão:** fundos financeiros (FIF) em funcionamento normal, não exclusivos, para público geral ou qualificado, das classes Renda Fixa, Multimercado, Ações e Cambial. Em classe com subclasses, público e exclusividade valem por subclasse, e cada subclasse é uma linha.
- **Histórico:** 38 meses de informe diário (36 da janela mais longa, o mês corrente e um de folga).
- **Motivo:** é o que uma pessoa física consegue comprar. Multimercado entra para ser reconhecido e reprovado com dados na tela, e não por falta deles.
- **Fora da base:** fundo exclusivo, para investidor profissional, FIDC, FIP, FMP-FGTS e fundo encerrado. Recebem a resposta de "não encontrei dados". FIDC e FIP não estão no informe diário, e a CVM não tem um campo que diga "estruturado".
- **Fundo de ações e cambial:** recebem condição desde a D52, salvo se outra regra os reprovar (FIC, histórico curto, reserva ou, no fundo de ações, os bloqueios da 4.1, D31) *(antes saíam como `sem_regra_aplicavel`)*.

### D22. FIC de renda fixa × fundo de fundos (4.2 × 4.4) — conflito
- **Conflito:** a 4.4 deixa de fora fundo de fundos. A 4.2 manda a reserva para fundo DI, e 210 dos 336 fundos DI da base são FIC.
- **Decisão:** FIC de renda fixa é aceito, sempre com condição e nunca com "recomenda" puro (`R44_FIC_RENDA_FIXA`). A mensagem diz que é FIC e que a 4.4 exclui fundo de fundos. FIC de qualquer outra classe fica de fora (`R44_FIC_FORA` e, para fundo de ações, `R44_FIC_ACOES_FORA`, D55).
- **É dado, não código:** a lista fica em `classes_fic_aceitas`. Esvaziá-la com um UPDATE reprova todo FIC na hora, sem rodar o ETL.
- **Descartada:** reprovar todo FIC. **Motivo:** a 4.2 quase não se aplicaria na prática, como em D1.

### D23. Fundo DI é classificado pela denominação
- **Campos estruturados testados, em 3.070 fundos de renda fixa:** o indicador de desempenho "DI de um dia" marca 346 dos 377 referenciados DI, mas também 1.351 que não são. Cruzado com a classe ANBIMA de duração baixa, ainda marca 215 errados e perde 86 certos. As subclasses não têm campo para isso.
- **Decisão:** fundo da classe Renda Fixa com "DI" e "Referenciado/Referenciada/Ref" na denominação, em qualquer ordem, e sem "Crédito Privado". Os dois padrões ficam em `padrao_nome_fundo_di` e `padrao_nome_fundo_di_exclusao`. O fundo com "Crédito Privado" na denominação fica como `renda_fixa` e, desde a D53, recebe "não recomenda".
- **Por que não fere a regra 1:** o padrão procura o termo que descreve o tipo do fundo. Nenhum fundo ou instituição é citado.
- **Na tela (Fase 6):** `classe_fundo_origem = denominacao` deve aparecer como "classificado pela denominação".
- **Consequência:** a classe é calculada no ETL. Mudar o padrão exige alterar o CSV e rodar o ETL (D15), ao contrário dos parâmetros lidos pelo motor.
- **Fundo "Simples"** sem "Referenciado DI" no nome continua como `renda_fixa`.

### D24. Prazo de resgate, público-alvo e dado ausente
- **Fonte:** `extrato_fi.csv` da CVM. `liquidez_dias` = dias do pedido ao pagamento + carência. Quando o pagamento vem menor que a conversão, os dois são somados, porque o campo foi preenchido como prazo posterior à conversão.
- **Extrato antigo:** é usado, e `data_extrato` deve aparecer na tela. Há extratos de 2015.
- **Dias úteis ou corridos:** ficam em `liquidez_tipo_dia`; a regra compara só o número de dias.
- **Liquidez nula** em 1.767 de 9.166 fundos: sem extrato, fundo fechado (não tem resgate) ou subclasse (pode ter prazo próprio, e o extrato é da classe). Nunca satisfaz regra de liquidez e gera a condição `R44_LIQUIDEZ_AUSENTE`. Pedido para a reserva dá "não recomenda".
- **Público qualificado:** `R44_PUBLICO_RESTRITO` gera a condição "exige perfil qualificado". Vale para fundo de renda fixa, de ações e cambial *(até a D52 valia só para renda fixa, porque num fundo sem outra regra a condição sozinha viraria recomendação)*.

### D25. Cota: repetição, zero e salto
- **Repetição na migração da RCVM 175:** entre 01/10/2024 e 22/12/2025, 11.328 pares de fundo e dia (2.706 fundos) aparecem duas vezes no informe, como `FI` e como `CLASSES - FIF`. A cota é igual em 10.993 pares e diferente em 335 (222 fundos). Em 9.617 pares tudo é igual; nos outros 1.711 muda a cota, o patrimônio ou o número de cotistas.
- **Decisão:** fica a linha `CLASSES - FIF` (`PREFIXO_TIPO_PREFERIDO` em `etl/lib/fundos.py`). Repetição dentro do mesmo tipo dá FALHA.
- **Motivo:** a classe é o registro que continua depois da migração. Nos 335 pares com cota diferente, a próxima cota sem repetição vem da classe em 320, e a cota da classe está mais perto dela em 217 (a do `FI`, em 118). Em 4 pares a cota do `FI` veio zerada; a da classe, em nenhum.
- **Efeito da escolha:** pequeno. A diferença mediana entre as duas cotas é de 0,15%, e passa de 1% em 48 pares. Contra a cota anterior, que quase sempre é do `FI`, a do `FI` está mais perto (212 a 123): a troca de série pode deixar um degrau desse tamanho no dia da migração.
- **Cota zerada ou negativa:** AVISO na silver (cerca de 1.000 linhas) e fora da gold.
- **Salto acima de 50% entre duas cotas seguidas:** rentabilidade nula com `motivo_nulo = salto_de_cota` nas janelas que contêm o salto. O histórico e o gráfico não mudam.
- **Por que 50%, e não os 30% do plano:** em 26/10/2026 o Ibovespa caiu 13,9%, e a mediana dos fundos de ações da base caiu 16,6% (a de todos os fundos, 1,8%). Nesse dia 166 fundos caíram mais de 30%: era mercado, não erro de cota. A série do Ibovespa não está na base; as outras contas saem do informe da CVM.
- **Onde fica:** constante `MAX_SALTO_COTA` em `etl/lib/dq.py`, junto dos outros limites de qualidade (D18). Não vai para `gold.parametros` porque não é critério da filosofia: diz se a cota é confiável, não se o fundo é bom.
- **Limites conhecidos:** desdobramento ou amortização abaixo de 50% não é detectado. No sentido contrário, 9 fundos (7 de ações e 2 multimercados) caíram mais de 50% em 26/10/2026, provavelmente por perda real, já que a cota não voltou ao nível anterior; ficam sem rentabilidade nas janelas que incluem o dia. Nos 38 meses há 75 saltos, em 47 fundos.
- **Idade do fundo:** menor data entre a constituição do fundo, a da classe e a primeira cota. A data da classe sozinha foi reiniciada pela RCVM 175.

### D26. % do CDI entre as mesmas datas
- **Decisão:** a janela termina na última data em que há cota e CDI, e o CDI é medido exatamente entre as datas usadas na cota.
- **Motivo:** o informe da CVM e o SGS param em dias diferentes. Um dia a mais de CDI em 12 meses muda o resultado em cerca de 0,4%, o bastante para trocar o veredito perto do piso.
- **Benchmark:** CDI para todas as classes de fundo, inclusive a de ações. Não há comparação com o Ibovespa, porque a série dele não está na base (D25).

### D27. "Instituição grande" de um fundo é o administrador (aprovada pelo usuário; implementada na Fase 4)
- **Situação ao decidir:** `emissor_segmento` de fundo estava nulo, e por isso nenhum fundo DI era aceito na reserva.
- **Decisão:** cruzar os 8 primeiros dígitos do CNPJ do **administrador** com o cadastro de instituições individuais do IF.data (BCB), que traz conglomerado prudencial e segmento S1 a S5. As DTVMs dos bancos grandes já aparecem lá com o segmento do conglomerado.
- **Por que não o gestor:** gestora não é supervisionada pelo BCB e costuma ficar fora do cadastro. Pelo gestor, 101 fundos DI com D+0 seriam S1; pelo administrador, 226.
- **Revisada em 15/12/2026 (D56):** "instituição grande" passou de S1 para S1 a S3. Os números desta decisão (226 fundos, 35 de 246) valem para S1.
- **Ressalva:** cerca de 35 dos 246 fundos DI com administrador S1 têm gestora independente. A instituição grande, nesse caso, guarda e fiscaliza, mas não escolhe os ativos.
- **Gestor:** o segmento do gestor também é gravado, e a tela mostra os dois. Gestor que não é de segmento grande gera uma condição (D36).
- **Fonte:** API Olinda do BCB (D36). Ela respondia HTTP 500 quando esta decisão foi tomada e voltou no mesmo dia.

## Fase 4: correções do motor (12/12/2026, aprovadas pelo usuário)

Testes em `tests/test_motor_correcoes.py`, um bloco por correção.

### D28. Regras de isento só para renda fixa direta (4.3)
- **Problema:** `R43_ISENTO_SEM_TAXA` e `R43_ISENTO_EQUIVALENTE_BRUTO` valiam para qualquer classe. Um FII é isento e não tem "% do CDI", então um FII de tijolo multi-multi-multi saía "recomenda com condição" por falta de uma taxa que não existe.
- **Decisão:** as duas regras só valem para `classes_renda_fixa_direta`.

### D29. Título vencido e título que vence depois do objetivo (4.3)
- **Vencido:** ano de vencimento anterior ao ano de referência dá "não recomenda" (`R43_TITULO_VENCIDO`). Antes saía recomendado para "objetivos com data". **Limitação:** o motor recebe só o ano, e um título vencido há meses no próprio ano corrente não é detectado.
- **Depois do objetivo:** a 4.3 manda levar o título até o vencimento. Se ele vence depois do prazo do objetivo, o dinheiro não está disponível na data: "não recomenda" (`R43_VENCE_DEPOIS_DO_OBJETIVO`). A folga aceita é `tolerancia_vencimento_objetivo_anos` (0).
- **Campo derivado novo:** `anos_alem_do_objetivo`, porque uma condição compara um campo com um valor ou parâmetro, nunca com outro campo. **Descartada:** criar um operador que compara dois campos, que complicaria a gramática por um único caso.
- **Exceção:** renda fixa bancária (CDB, LCI ou LCA) com liquidez até `liquidez_max_reserva_dias`, sem olhar o tipo. O resgate não depende do vencimento. *(A primeira versão aceitava só CDB; ampliada pelo usuário em 12/12/2026.)*
- **Limitação, Tesouro Selic com objetivo curto:** Tesouro Selic 2028 para objetivo em 1 ano sai "não recomenda", embora possa ser resgatado antes. A causa é a exceção valer só para renda fixa bancária, e não a falta de `liquidez_dias` do Tesouro (D19): testado em 13/12/2026, com liquidez 0 ou 1 o resultado é o mesmo. O motor não foi mudado.
- **Reserva:** fica fora desta regra, porque `R42_RESERVA_SO_PRODUTOS_ACEITOS` já decide.

### D30. FII sem tipo ou híbrido e fundo sem classe (critério da D10)
- **Decisão:** "recomenda com condição", com a mensagem "Não encontrei dados de…" (`R45_TIPO_NAO_DEFINIDO`, `R44_FUNDO_SEM_CLASSE`). Os tipos tratados como indefinidos ficam em `tipos_fii_sem_predominancia`.
- **Risco aceito:** um FII sem tipo na base pode ser de desenvolvimento ou de agro. Por isso a condição manda conferir exatamente isso.

### D31. Fundo de ações é renda variável (4.1)
- **Decisão:** os dois bloqueios da 4.1 (prazo do objetivo e iniciante) passam a valer para as classes de `classes_fundo_renda_variavel` (`acoes`). Cambial fica fora: a 4.1 trata dólar como etapa própria.

### D32. Toda recomendação tem objetivo (seção 3 do enunciado)
- **Problema:** título sem vencimento e fundo sem liquidez saíam recomendados sem objetivo. LCI de liquidez diária sem vencimento saía "recomenda" pleno, contra a D10.
- **Decisão:** o objetivo diz o que falta saber ("objetivo com data (a definir pelo vencimento)", "a definir pelo prazo de resgate do fundo"). Título de liquidez diária sem vencimento ganhou regra própria (`R43_LIQUIDEZ_DIARIA_SEM_VENCIMENTO`).
- **Garantia:** um teste varre as combinações de características de renda fixa, fundo e renda variável e exige objetivo em toda recomendação.

### D33. FII que investe em outros FIIs é fundo de fundos (4.4 por analogia)
- **Decisão:** "não recomenda" (`R44_FII_FUNDO_DE_FUNDOS`), para os tipos em `tipos_fii_fundo_de_fundos`.
- **O enunciado não diz isso:** a 4.4 exclui "fundo de fundos" ao falar de fundos de investimento, e a 4.5 não cita FII de FIIs. É uma analogia, e o nome da regra diz isso na tela.
- **Descartada:** tratar como FII complementar, ao lado do de papel. **Motivo:** a razão da 4.4 (investir por meio de outro fundo) é a mesma.

### D34. Piso de 90% do CDI para CDB, LCI e LCA pós-fixados
- **O corte não vem do enunciado.** A 4.4 fixa piso só para fundo. Sem piso, um CDB de banco grande a 70% do CDI saía "recomenda" pleno.
- **Decisão:** abaixo de `piso_cdi_rf_bancaria` (0,90) o título recebe condição, nunca reprovação. Exatamente 90% não dispara.
- **Isentos** são comparados pelo equivalente bruto (4.3), não pela taxa nominal: com IR de 15%, uma LCI a 80% do CDI equivale a 94,1% e passa; a 76%, equivale a 89,4% e recebe a condição. Por isso são duas regras, `R43_PISO_CDI_BANCARIA` e `R43_PISO_CDI_BANCARIA_ISENTO`, com o mesmo parâmetro.

### D35. Quando um FII é de agro (4.5)
- **Problema:** a 4.5 exclui FII de agro, mas o informe da CVM não tem esse campo (`Segmento_Atuacao` diz "Outros" ou "Multicategoria").
- **Agro, e portanto reprovado:** denominação com o termo regulatório "Fiagro" **e** maioria de imóveis rurais. "Fiagro" é o nome legal da categoria (Fundo de Investimento nas Cadeias Produtivas Agroindustriais, Lei 14.130/2021).
- **Meio-termo:** maioria de imóveis rurais sem "Fiagro" na denominação deixa `tipo_fii` nulo. O FII recebe "recomenda com condição", com o aviso de conferir se é de agro (`R45_TIPO_NAO_DEFINIDO`).
- **Por que o meio-termo:** no informe de 2026, só 6 dos 1.456 FIIs têm "Fiagro" no nome, e só 1 deles está em bolsa. Sem ele, FIIs de fazendas e silos que passam no multi-multi-multi sairiam "recomenda" como tijolo.
- **Ampliada em 12/12/2026 (aprovada pelo usuário):** a categoria do cadastro da B3 (D37) também define o tipo. Fiagro listado é `agro` (51 fundos com ticker, não recomenda) e FI-Infra listado é `infraestrutura` (39, recomenda com condição), sem exigir imóveis rurais. É classificação oficial, não leitura do nome, e cobre fundos que não entregam o informe de FII à CVM.
- **Nome comercial nunca conta** ("Agro", "Terra"): não é categoria regulatória, e usá-lo seria julgar pelo nome (regra 1).
- **Como se mede "rural":** no nome do imóvel, "fazenda", "sítio", "silo" e "imóvel rural" (`padrao_imovel_rural`); no endereço, só "zona rural" e "área rural" (`padrao_endereco_rural`). "Fazenda" no endereço costuma ser nome de bairro, e a descrição livre gerava falso positivo: as duas saíram depois do ensaio.

### D36. Tabela de emissores (`gold.ref_emissores`)
- **Fonte:** `IfDataCadastro`, API Olinda do BCB, que é a interface documentada. O ETL usa o trimestre mais recente publicado: a API responde 200 com lista vazia para trimestre ainda não publicado, então ele recua até 5 trimestres e, se nenhum tiver dados, dá `raise`.
- **Quem entra:** só instituição ativa (`Situacao = A`): 1.666 na posição de setembro de 2026, 69 delas em S1. Instituição em liquidação ou encerrada não entra e cai em "não encontrei dados do emissor".
- **Segmento ausente:** 155 instituições ativas, quase todas de pagamento, não têm segmento no BCB. Fica nulo, nunca estimado pelo conglomerado.
- **Apelidos:** `etl/seeds/ref_emissores_aliases.csv` liga o nome comercial ao CNPJ, e só isso. O porte não pode ser digitado: `check_no_hardcode` reprova uma coluna de segmento nesse arquivo. Apelido que aponte para CNPJ fora do cadastro dá FALHA.
- **Gestor do fundo:** `gold.fundos` ganhou `gestor_segmento`, e o motor, o campo de mesmo nome. Num fundo que se enquadra na reserva, gestor que não é de segmento grande gera a condição `R42_GESTOR_FORA_DO_CADASTRO`, nunca reprovação.
- **O aviso do gestor não prova independência:** dos 226 fundos DI D+0 com administrador S1, 125 recebem o aviso, e 97 deles têm gestora dos próprios grupos dos bancos grandes, que não é supervisionada pelo BCB e por isso não está no cadastro. A mensagem diz isso. **Descartada:** ligar a gestora ao banco pelo nome, porque seria julgar por nome (regra 1).
- **Fora:** porte de empresa não financeira ("empresa gigante"). Toda debênture recebe "não encontrei dados do emissor".

### D37. Ticker dos FIIs pelo cadastro da B3
- **Problema:** o informe da CVM traz ISIN, não ticker. O ISIN se repete entre fundos diferentes, é provisório em centenas deles e nem sempre bate com o negociado.
- **Decisão:** usar a lista e o detalhe de fundos do site da B3, que trazem ticker e CNPJ juntos. A ligação com a CVM é por CNPJ, sem nenhum desempate por nome.
- **Universo:** todos os FIIs, Fiagros e FI-Infra listados com ticker (523, 51 e 39 em 12/12/2026), nunca uma lista escolhida. Fundo sem informe na CVM continua na base, sem dados.
- **Risco aceito:** é o serviço interno da página da B3, **não uma API documentada**. JSON inválido, campo ausente, total de fundos que não fecha ou menos de 95% dos tickers, CNPJs e nomes legíveis param a etapa com `FormatoInesperado`, antes de gravar, dizendo a fonte e o arquivo a ajustar. As tabelas da carga anterior continuam valendo.
- **Descartadas:** ISIN + COTAHIST (deixava fora dezenas de fundos negociados e exigia desempate por nome) e lista manual de tickers (contra a regra 1).

### D38. Tipo do FII pela composição do ativo (4.5)
- **Decisão:** um grupo de ativos com pelo menos `fii_corte_tipo_predominante` (50%) do total investido define o tipo: imóvel pronto para renda (tijolo), CRI, LCI, LIG e debênture (papel), terreno e imóvel em obra (desenvolvimento), cotas de FII (fundo de fundos). Fonte: informe mensal da CVM.
- **Híbrido:** nenhum grupo chega ao corte, mas a soma deles chega.
- **Nulo:** o ativo está fora desses grupos (imóvel dentro de empresa, por exemplo) ou não há informe. Recebe condição (D30), com o motivo em `tipo_motivo`.
- **Fundo de fundos exige `fii_min_fundos_na_carteira` (10) FIIs diferentes.** Vinte fundos têm quase tudo em cotas de um único FII, que é um veículo próprio com imóveis ou papéis dentro. Eles não são fundos de fundos, e o tipo fica nulo.
- **A tela mostra a composição:** a mensagem da reprovação traz o percentual em cotas de FIIs e o número de FIIs na carteira, para o usuário ver o dado que decidiu.
- **Imóvel pronto à venda não é desenvolvimento:** pode ser estoque de incorporação ou fundo de renda vendendo a carteira, e o informe não diz qual.
- **Onde ficam os cortes:** em `gold.parametros`. A silver guarda só fatos, e a etapa `40_gold_fii` aplica os cortes depois da 39, lendo a tabela.

### D39. Imóveis, inquilinos, regiões e vacância do FII (4.5)
- **Inquilino é aproximação:** a CVM dá uma linha por locatário de cada imóvel, com o setor e sem o nome. O mesmo locatário em dois imóveis conta duas vezes.
- **Não contam:** linha "vago" e linha do modelo em branco da CVM que o administrador não apagou ("Setor1", "SetorN", sem receita), mais da metade das linhas no informe de 2026.
- **Inquilino único** só quando a linha responde por pelo menos `fii_min_receita_inquilino_unico` (90%) da receita do imóvel. Menos que isso é informe resumido, e o número fica nulo. Menos linhas que imóveis, abaixo do mínimo exigido, também.
- **Inquilino único não reprova papel nem infraestrutura** (aprovada pelo usuário): num FII de papel, o imóvel é uma fatia pequena da carteira. A regra usa `tipos_fii_complementares`.
- **Região é a UF** lida no endereço. Endereço sem UF fica nulo, não zero: se as UFs lidas não bastam para o mínimo e há endereço ilegível, `n_regioes` fica nulo e o FII recebe condição, não reprovação.
- **Vacância:** parte dos fundos preenche o campo ao contrário (1 = ocupado) e não dá para saber quais. Acima de `fii_max_vacancia_confiavel` (50%) ela fica nula. Nenhuma regra usa vacância.

### D40. Dividend yield do FII: preço de mercado na resposta, CVM só para conferir
- **A divergência:** no HGLG11, em 12/12/2026, o DY de 12 meses é 9,70% pelo Yahoo e 8,01% pela CVM. Os dois estão certos, com bases diferentes:

| Base | Conta | DY |
|---|---|---|
| Preço de mercado | R$ 13,55 de proventos / R$ 139,75 | 9,70% |
| Cota patrimonial, proventos do Yahoo | soma de provento do mês / cota patrimonial do mês (perto de R$ 166), nov/2025 a out/2026 | 8,12% |
| Cota patrimonial, campo da CVM | soma de `Percentual_Dividend_Yield_Mes` nos mesmos meses | 8,01% |

  Na mesma base a diferença cai de 1,69 para 0,11 ponto. O resto do caminho até 9,70% é o preço: a cota negocia abaixo do valor patrimonial.
- **Na resposta ao usuário entra o DY sobre o preço:** proventos com data ex nos últimos 12 meses / último fechamento. É o que recebe quem compra hoje, e o campo da CVM falha demais: 273 dos 613 fundos têm algum mês zerado ou ausente, e 22 têm valor impossível (um chega a 137% num mês).
- **A CVM vira conferência:** `silver.fii_dy` guarda os dois DY na base patrimonial, e `dq_checks` avisa se menos de 80% baterem. No ensaio, 136 de 151 comparáveis (90%) ficam a até 1 ponto e 121 (80%) a até 0,5.
- **Mês do provento:** o da data-com (último pregão antes da data ex). A cota patrimonial é ajustada pelos desdobramentos, como o Yahoo já faz com os proventos.
- **DY nulo sempre tem motivo:** sem histórico de preço, sem negócio há mais de 30 dias, menos de 12 meses de histórico, nenhum provento na fonte (nunca "0%") ou salto de preço acima de 50% na janela.
- **DY alto não é renda garantida:** a soma inclui amortização e pagamento extraordinário, e preço em queda infla o resultado. O DY não entra em nenhuma regra.
- **Fonte:** Yahoo Finance (chart v8), que **não é API oficial**. Uma passada por carga, 0,3 s entre chamadas e até 3 novas tentativas curtas (2, 5 e 10 s), só em erro de rede, HTTP 429 ou 5xx. Símbolo desconhecido (404) vira AVISO. Param a carga, antes de gravar: benchmark sem preço, 5 falhas seguidas, mais de 5% de falhas ou mais de 40% sem preço.
- **Conferência com a B3:** todos os 447 fundos que negociaram de setembro a novembro de 2026 têm preço no Yahoo. Em 20.565 pregões comparados com o COTAHIST, 94% são iguais e 2,4% diferem em mais de 1%, em fundos de pouca liquidez.
- **Erros do Yahoo corrigidos na silver:** até 5 pregões com o preço 10 vezes ou mais fora de escala, que depois volta, são descartados (8 de 298 mil no ensaio). O `fechamento_ajustado` do Yahoo não é usado: um preço errado na véspera de um provento estraga a série inteira para trás, e aconteceu com um dos maiores FIIs. O ajuste é recalculado com os proventos e bate com o do Yahoo em 486 de 497 símbolos (até 2%).

### D41. Benchmark de FII: ETF que replica o IFIX
- **Decisão:** o benchmark `ifix_proxy` é um ETF, porque o Yahoo não tem histórico do IFIX. O símbolo fica só em `etl/seeds/ref_benchmarks.csv`. `check_no_hardcode` reprova o símbolo, ou só as letras dele, em qualquer outro arquivo de `src/`, `app/`, `etl/` e `resources/`.
- **Comparação justa:** o ETF reinveste os proventos, então a variação da cota já é retorno total. O FII é comparado pelo `fechamento_ajustado`, que também reinveste. A tela diz que é um ETF, não o índice: a taxa do ETF fica dentro do número.
- **Tabelas próprias:** `gold.benchmarks_mercado` e `gold.benchmark_mercado_rentabilidade`. A `30_gold_benchmarks` depende do SGS e regrava a tabela dela inteira.

### D42. Rentabilidade do FII e aviso de dividend yield alto
- **Aviso, não regra:** DY de 12 meses acima de `dy_alerta_fii` (20%, em `gold.parametros`) aparece com o texto de `dy_alerta_fii_texto`. O valor continua visível. `gold.fii.dy_aviso` é só texto para a tela: nenhuma regra o lê, e um teste prova que o veredito não muda.
- **Rentabilidade** (`gold.fii_rentabilidade`, 12/24/36 meses): preço ajustado pelos proventos, ou seja, com reinvestimento. O benchmark é medido entre as mesmas datas do fundo (D41).
- **Só conta pregão com negócio.** Nos outros o Yahoo repete o último preço. O último negócio do fundo pode ter até 30 dias, e o do início da janela, até 5 dias antes da data alvo.
- **Nula sempre com motivo:** `sem_historico_de_preco`, `sem_negocio_recente`, `historico_insuficiente`, `sem_negocio_no_inicio_da_janela`, `salto_de_preco` (mais de 50% entre dois negócios) ou `provento_atipico` (provento acima de `fii_max_provento_sobre_preco`, 50% do preço da véspera, em `gold.parametros`). O último existe porque reinvestir uma devolução de capital inventa retorno: um fundo sem cotistas informados aparecia com 895% em 36 meses.
- **Limite:** erro do Yahoo menor que 10 vezes e queda real abaixo de 50% não se distinguem, e o preço é usado como veio.

## Fase 5: parser da entrada livre (13/12/2026, aprovadas pelo usuário)

### D43. Título vencido no próprio ano (completa a D29)
- **Decisão:** campo booleano `vencido`, calculado fora do motor pela data completa de vencimento e a data de hoje. `R43_TITULO_VENCIDO` dispara com ano anterior ao de referência **ou** com `vencido = true`. O motor continua sem ler o relógio.
- **Limitação:** só funciona com data completa. Com "vencimento 2026" o campo fica ausente e a regra não dispara.
- **Limitação mantida:** prazo e alíquota de IR seguem pela diferença de anos. Em dezembro de 2026, um título de janeiro de 2028 conta como 2 anos (varal, IR de 15%), embora falte pouco mais de 1. **Descartada:** contar em dias, porque mudaria vereditos já validados a dois dias da entrega.

### D44. Título do Tesouro fora da base (4.3)
- **Problema:** um título inexistente, mas com características boas, saía "recomenda" pleno.
- **Decisão:** `R43_TESOURO_FORA_DA_BASE` dá "recomenda com condição" quando `fonte_dados = texto`. A condição é confirmar que o título existe e está à venda. As outras regras seguem valendo: vencimento de 2040 em diante continua reprovado.

### D45. Ticker com final 3 a 8 é tratado como ação
- **Decisão:** sem dado de ações na base, a classe vem da convenção de códigos da B3 (final 3 a 8). A resposta diz que não encontrou dados e que não confirmou se o código existe. O final é característica do tipo de papel, não nome de ativo.
- **Limitação:** código inexistente com esse final também recebe a regra 4.6, que é sempre com condição.
- **Final 11 não define classe:** pode ser FII, ETF ou unit. Fora da base, a resposta só diz que não encontrou.

### D46. Previdência e dólar (4.1)
- **Decisão:** duas regras só com efeito de condição, `R41_PREVIDENCIA` e `R41_DOLAR`. O texto segue a ordem de alocação da 4.1 e não traz nenhum critério além dela (nem taxa, nem PGBL ou VGBL, nem percentual em dólar).
- **Reserva:** pedido de previdência ou dólar para a reserva de emergência continua "não recomenda", pela regra da 4.2 (D9).

### D47. Parser: na dúvida, perguntar
- **Emissor:** só é aceito sem perguntar quando o nome digitado é igual a um apelido ou nome do cadastro, descontados termos genéricos ("banco", "S.A."). Semelhança nunca é aceita sozinha: no máximo vira lista para o usuário escolher. Assim um banco desconhecido cujo nome contém o de um grande nunca herda o segmento dele.
- **O que entra na lista** (ajustado em 13/12/2026, depois do teste com os catálogos reais): nome com erro de digitação, apelido com palavra a mais, e nome parcial só quando a primeira palavra distintiva da instituição foi digitada ou quando ela tem apelido. Os outros nomes parciais saem como "não encontrei". **Motivo:** uma palavra do meio do nome, como uma cidade, trazia cooperativas sem relação com o texto.
- **Só palavras genéricas não geram lista:** palavras que dizem o tipo, o porte ou o alcance da instituição ("cooperativa de crédito", "pequeno") não identificam nenhuma, e a resposta é "não encontrei".
- **Total na tela:** quando há lista de emissores ou de títulos do Tesouro, a resposta diz quantos combinam e, se passam do limite mostrado, como escrever para ir direto.
- **Distribuidor:** "pela X", "via X" ou "na X" depois de outro nome é quem vende, não quem emite.
- **Nome nunca decide:** o nome só serve para achar a linha na base. O motor recebe características.
- **Prazo do objetivo em meses** é arredondado para baixo, com mínimo de 1 ano, porque 0 significa reserva de emergência.
- **Fora:** LLM. Texto que as expressões regulares não entendem volta como "não identifiquei", com o que foi lido.

## Fase 6: app e hospedagem (13/12/2026, aprovadas pelo usuário)

### D48. Credencial do app: service principal com o mínimo de acesso
- **Decisão:** o app publicado entra com um service principal só dele, por OAuth, e nunca com o token pessoal do dono, que carregaria todos os poderes dele.
- **O que limita o acesso:** o Unity Catalog (`USE CATALOG` em `arko`, `USE SCHEMA` e `SELECT` só em `arko.gold`), o escopo `sql` do segredo e o entitlement, que é só o de Databricks SQL. No warehouse, `Can use`.
- **Escopo `sql` com "Full access":** a opção "Restricted query" (`sql:restricted-query`) não funciona com o conector Python, que recebe `access_denied` ao abrir a sessão (`OpenSession`). "Full access" vale só para a API de SQL; quais dados o app lê continua sendo decidido pelo Unity Catalog.
- **Validade:** o segredo foi criado com 18 dias e vence em 31/12/2026. Revogar quando a Arko confirmar que não precisa mais do app no ar (README).

### D49. Histórico diário dos FIIs: visão na gold
- **Problema:** o preço diário dos FIIs só existia em `silver.fii_precos`, e o app só lê a gold (D48).
- **Decisão:** `arko.gold.fii_historico` é uma visão sobre essa tabela, com ticker, data e os dois fechamentos, só em pregão com negócio (D42). O app lê pelo `SELECT` que já tem na gold. **Descartadas:** dar ao app acesso à silver, que abriria mais do que o gráfico precisa, e copiar os dados para outra tabela.
- **O ETL e a visão:** a carga troca a tabela inteira com `CREATE OR REPLACE TABLE`, num comando só. A visão guarda a consulta e procura a tabela pelo nome, então mostra a carga nova sem ser recriada. Se uma dessas colunas mudar de nome, a visão para de funcionar, e o app avisa que não conseguiu ler o histórico.
- **Fora do ETL:** é criada uma vez por `scripts/criar_visoes.py`. Num catálogo novo, só depois da primeira carga da silver.

### D50. Gráfico e tabela de rentabilidade na tela
- **Onde há gráfico:** FII (contra o ETF do IFIX), fundo (CDI) e Tesouro (CDI ou IPCA, conforme o título). Nas outras classes, "sem histórico de preço na base".
- **Janela sem cálculo** aparece na tabela com o motivo. Se o ativo é novo demais para as três janelas, o gráfico vai do primeiro dia até o último, desde que não haja salto de mais de 50% num dia.
- **Tesouro com juros semestrais:** a rentabilidade é nula (D17), e o gráfico mostra a taxa de compra, com o aviso de que não é rentabilidade.
- **IPCA em meses cheios:** o índice de um mês só vale a partir do último dia dele.
- **"NENHUM destes"** aparece em toda lista de candidatos, menos quando o texto tem dois ativos e a pessoa só escolhe qual analisar primeiro.
- **Cache:** nenhum. Abrir a conexão custa cerca de 2 s, e cada análise usa uma só.

### D51. O que a aba pública de auditoria mostra
- **Decisão (aprovada pelo usuário):** só as consultas em que um ativo foi identificado, com o número das que ficaram ocultas. A tabela guarda todas. **Motivo:** o link é público, e a tabela recusa apagar linhas.
- **Limite aceito:** um texto impróprio que se pareça com um ativo, como um CDB de banco inventado, ainda aparece.

### D52. Fundo de ações, fundo cambial e alternativa do emissor reprovado (14/12/2026)
- **Problema:** fundo de ações e fundo cambial terminavam sem veredito, contra o enunciado, que pede veredito, objetivo e regras em toda resposta (seção 3).
- **Fundo de ações** (`R44_FUNDO_ACOES`, derivada de 4.4 e 4.6): recomenda com condição, para aposentadoria. A 4.4 só vê vantagem no fundo sobre o ativo direto para valor pequeno ou ativo que a pessoa física não compra direto, e ação ela compra direto. A condição manda ficar no fundo só com valor pequeno e, fora disso, comprar ações pelos três filtros da 4.6. A alternativa vai na mensagem, porque a tela só mostra o campo `alternativa` em "não recomenda".
- **Descartada:** "não recomenda". **Motivo:** o app não pergunta o valor a investir e não consegue afastar a exceção do valor pequeno.
- **Fundo cambial** (`R41_FUNDO_CAMBIAL`, derivada de 4.1): recomenda com condição, como o dólar (D46), porque é a exposição a dólar da última etapa da ordem de alocação.
- **O que continua reprovando os dois:** FIC (D22), histórico curto e pedido para a reserva. No fundo de ações, também o prazo curto e o perfil iniciante (D31).
- **Público restrito:** `R44_PUBLICO_RESTRITO` passou a valer também para ações e cambial.
- **Alternativa de `R43_FGC_NAO_E_CARTA_BRANCA` e `R43_FGC_EMISSOR_SEM_DADOS`:** falava só em prazo, mesmo para um CDB de liquidez diária. Agora cita a reserva (os dois produtos da 4.2) e o prazo.
- **Resultado:** nenhuma classe de fundo que o ETL ou o parser produzem fica sem veredito (conferido por teste).

### D53. Fundo de crédito privado (14/12/2026, aprovada pelo usuário)
- **Problema:** um fundo com "Crédito Privado" no nome, acima do CDI e com histórico longo, saía "recomenda com condição". Uma debênture sem dados do emissor já saía "não recomenda" (D10).
- **Decisão:** fundo cuja denominação informa crédito privado recebe "não recomenda" (`R44_FUNDO_CREDITO_PRIVADO`, prioridade 17).
- **Motivo:** a 4.3 só aceita crédito privado de empresa gigante, e o app não tem os emissores da carteira do fundo. Risco de crédito sem dados não é recomendado (D10).
- **O enunciado não diz isso:** a 4.3 fala do título, não do fundo. É uma analogia, e o nome da regra diz isso na tela.
- **Como é reconhecido:** a expressão de `padrao_nome_fundo_credito_privado` é procurada na denominação do fundo na base ou, se ele não estiver na base, no texto digitado. O resultado é a característica `eh_credito_privado`. O padrão é dado: um UPDATE muda o resultado na consulta seguinte, sem rodar o ETL.
- **Por que não fere a regra 1:** como na D23, o padrão procura o termo que descreve o tipo do fundo. Nenhum fundo ou instituição é citado.
- **Ordem de publicação:** primeiro o código, depois a tabela. Sem o parâmetro, o campo fica falso e nada muda.
- **Descartada:** "recomenda com condição". **Motivo:** trataria o risco de crédito do fundo de forma mais branda que o da debênture, contra a D10.
- **Descartada:** reaproveitar `padrao_nome_fundo_di_exclusao`, que hoje tem a mesma expressão. **Motivo:** ele serve para classificar fundo DI no ETL, e mudar um critério mudaria o outro sem querer.
- **Limite:** só pega o que o nome informa. Pelo cadastro da CVM, são cerca de 908 de 3.207 fundos de renda fixa, uns 28%. Um fundo com crédito na carteira e sem o termo no nome continua passando, como o BTG Crédito Corporativo.

### D54. Ação sem histórico nem fundamentos, com aviso na tela (14/12/2026, aprovada pelo usuário)
- **Decisão:** quando a classe é ação e o veredito é "recomenda" ou "recomenda com condição", a tela avisa que os três filtros da 4.6 não são avaliados e pede para conferi-los antes de comprar. Em "não recomenda" o aviso não aparece, porque pediria para conferir antes de comprar um ativo reprovado. Regras e CSV não mudam.
- **Motivo:** o enunciado não dá cortes para os filtros, então dados novos não mudariam o veredito. Inventar um corte seria decidir por conta própria.
- **Custo aceito:** a resposta de ação continua sem gráfico e sem fundamentos, que o enunciado pede.
- **Descartada (A):** histórico de preço de uma lista fixa de ações. **Motivo:** lista manual de tickers já tinha sido descartada (D37), só cobriria os códigos listados e exigiria carga nova na véspera da entrega.
- **Descartada (B):** A mais fundamentos da CVM (DFP/ITR e FCA). **Motivo:** ingestão e validação novas não cabem no prazo, e sem cortes o veredito seria o mesmo. Fica como caminho futuro.

### D55. Redação de três mensagens e alternativa do FIC de ações (14/12/2026, aprovada pelo usuário)
- **FIC de ações:** `R44_FIC_FORA` foi dividida em duas. `R44_FIC_ACOES_FORA` cobre as classes de `classes_fundo_renda_variavel` e oferece um fundo de ações que não seja FIC, se o valor for pequeno, ou ações direto pelos três filtros da 4.6. `R44_FIC_FORA` segue com a alternativa de renda fixa para as demais classes. Veredito, efeito e prioridade não mudam. **Motivo:** quem pede um fundo de ações recebia renda fixa como alternativa.
- **As duas regras mantêm o teste contra `classes_fic_aceitas`:** um UPDATE nessa lista continua valendo para qualquer classe.
- **Emissor:** `R43_FGC_EMISSOR_SEM_DADOS` escrevia "do emissor não informado", e `R43_CREDITO_PRIVADO_SEM_DADOS` repetia o cabeçalho da resposta ("Não encontrei dados de" seguido do emissor). Agora a regra diz o que falta, a tabela de porte de empresas, e cita o emissor entre parênteses.
- **Sem regra:** a resposta deixou de dizer que o informado "não basta", o que sugeria que mais dados dariam um veredito. Agora diz que a filosofia não tem regra e que isso não é aprovação nem reprovação.

### D56. Banco grande = S1 a S3 e piso de 90% do CDI para o fundo DI na reserva (15/12/2026, aprovada pelo usuário)
- **Origem:** feedback da Arko por WhatsApp em 15/12/2026. (1) O Inter e o BNP Paribas, ambos S3 no BCB, contam como banco grande. (2) Na reserva, fundo DI D+0 de instituição grande rendendo uns 90% a 95% do CDI é aceitável; abaixo disso é "quase poupança" e fica de fora. Seções do enunciado: 4.2 (reserva: "instituição grande", "banco grande"), 4.3 (FGC não é carta branca) e 4.4 (piso de 100% do CDI).
- **A) `segmentos_banco_grande` passa de `["S1"]` para `["S1", "S2", "S3"]`.** Afeta `R42_RESERVA_CDB`, `R42_RESERVA_FUNDO_DI`, `R42_RESERVA_SO_PRODUTOS_ACEITOS`, `R42_GESTOR_FORA_DO_CADASTRO`, `R43_FGC_NAO_E_CARTA_BRANCA` e `R43_FGC_BANCO_GRANDE`, sem mudar código.
- **Por que S1 a S3 e não só os dois bancos:** o julgamento não pode depender do nome (regra 1), e o app não tem o porte do grupo (o BNP é grande como grupo global, mas S3 no Brasil). Dado de porte do grupo não existe na base. A faixa de segmentos é uma **simplificação por falta desse dado**. Efeito colateral: as demais 129 instituições S3 e as 43 S2 também passam a contar como grandes.
- **Descartada:** seed de CNPJs de grupos globais com override do segmento (D36 proíbe porte digitado e a lista de grupos exigiria critério e fonte que não temos).
- **B) Novo parâmetro `piso_cdi_fundo_di_reserva = 0.90`.** É o **limite inferior da faixa** dita pela Arko (90% a 95%). Fundo DI D+0 de instituição grande só serve à reserva com `rentab_vs_cdi_12m` maior ou igual a ele (90% exato passa). Abaixo, deixa de ser isento do piso de 100% (D1) e `R44_PISO_CDI` o reprova.
- **Onde:** a condição entrou nas quatro regras que repetem o bloco do fundo DI D+0 de instituição grande (`R44_PISO_CDI` com `gte`; `R42_RESERVA_FUNDO_DI`, `R42_RESERVA_SO_PRODUTOS_ACEITOS` e `R42_GESTOR_FORA_DO_CADASTRO` com `nao` sobre `lt`), para as quatro concordarem.
- **Rentabilidade ausente:** nas três regras da reserva, `nao lt` aceita o valor nulo (o motor nunca compara `None`), e o fundo mantém a condição de `R44_FUNDO_SEM_DADOS`. Usar `gte` ali reprovaria por falta de dado, o que a seção 5 do CLAUDE.md não faz sem risco de crédito.
- **Reversível:** os dois valores são linhas de `gold.parametros`. `UPDATE arko.gold.parametros SET valor = '["S1"]' WHERE chave = 'segmentos_banco_grande'` volta ao critério antigo, e `piso_cdi_fundo_di_reserva` com `0` ou outro valor ajusta o piso. Vale até a próxima carga; o permanente é editar `etl/seeds/parametros.csv`.
- **Alterado:** `etl/seeds/parametros.csv` (59 para 60 parâmetros), `etl/seeds/regras.csv` (57 regras, 4 editadas), seção 2 do CLAUDE.md (linha do banco grande), testes e README. D1 e D27 ganharam nota de revisão. Falta o `gold_regras_parametros` no Databricks.

### D57. Limitações conhecidas aceitas na auditoria final (15/12/2026)
Auditoria só de leitura, feita na véspera da entrega, sem achado que mude veredito por nome de ativo, exponha segredo ou derrube o app. Estas limitações foram vistas e **ficam como estão** por falta de prazo para mexer em código, regra e carga com segurança.

- **(a) Prazo de IR por ano-calendário.**
  - **O que é:** o motor calcula `(vencimento_ano - ano_ref) x 365` dias, porque só recebe o ano (D29, D43).
  - **Impacto:** um título que vence em janeiro, dois anos adiante, pode cair numa faixa de IR menor ou maior que a real. Afeta a alíquota exibida, a mensagem do varal e o equivalente bruto dos isentos.
  - **Por que foi aceito:** a data completa não chega ao motor, e o enunciado não pede cálculo ao dia.
  - **Com mais tempo:** calcular `dias_ate_vencimento` fora do motor, quando houver data completa, e passá-lo como característica.
- **(b) Carga do Yahoo tolera falhas (ver D40).**
  - **O que é:** a carga aceita até 5% dos FIIs com falha de acesso e até 40% sem preço.
  - **Impacto:** o FII sem preço e sem DY segue como "recomenda com condição", com aviso. O alerta fica em `gold.dq_checks`, e a etapa não para. Isso é uma exceção à letra do CLAUDE.md §3.
  - **Por que foi aceito:** o Yahoo não é API oficial, e 117 dos 613 fundos listados não existem lá (D40). Parar a carga por isso deixaria o app sem nenhum preço.
  - **Com mais tempo:** tolerar só `nao_encontrado` e `sem_pregao`, e parar a carga em falha de rede ou de formato.
- **(c) Warehouse frio, sem timeout explícito.**
  - **O que é:** a conexão com o SQL Warehouse não define timeout nem limite de tentativas.
  - **Impacto:** com o warehouse frio, a primeira consulta leva cerca de 30 s ou mais, e o spinner pode demorar mais se ele estiver fora do ar.
  - **Por que foi aceito:** o app trata a falha de conexão com mensagem fixa, e a espera é a do plano gratuito.
  - **Mitigação:** acordar o warehouse antes de usar o app.
  - **Com mais tempo:** definir timeout e limite de tentativas na conexão, para cair na mensagem de base indisponível.
- **(d) Objetivo vindo de regra de efeito mais leve.**
  - **O que é:** quando nenhuma regra do efeito vencedor tem `objetivo`, o objetivo exibido vem de uma regra de efeito mais leve que também disparou.
  - **Impacto:** a linha "objetivo" pode citar um objetivo de uma regra que não decidiu o veredito. O veredito e as regras listadas não mudam.
  - **Por que foi aceito:** é só rótulo, e mexer no motor na véspera pede nova rodada de testes.
  - **Com mais tempo:** filtrar pelo efeito vencedor antes de escolher o objetivo, como diz o contrato do CLAUDE.md §5.
- **(e) Aba Auditoria pública (D51).**
  - **O que é:** a aba mostra o texto digitado das 100 consultas mais recentes com ativo identificado.
  - **Impacto:** quem digitar dado pessoal o expõe. A tela avisa para não digitar.
  - **Por que foi aceito:** a Arko pediu o registro das consultas, e D51 já reduz o que aparece.
  - **Com mais tempo:** mostrar só o ativo identificado e as características, sem o texto cru.
- **(f) Parâmetros reservados para ação.**
  - **O que é:** `valor_mercado_min_empresa_gigante` e `segmentos_empresa_gigante` estão reservados para a classe ação e não têm uso nas regras atuais, porque não há fundamentos de ação na base.
  - **Impacto:** alterá-los não muda nenhum veredito.
  - **Por que foi aceito:** a classe de renda variável escolhida foi o FII (D54).
  - **Com mais tempo:** ligar os dois a fundamentos de ação e a uma tabela de porte de empresas.
- **(g) Banco grande = S1 a S3, sem porte do grupo (D56).**
  - **O que é:** em 15/12/2026 a Arko disse por WhatsApp que Inter, BNP Paribas, BTG e Safra contam como banco grande e que bancos como o Master são pequenos. S1 a S3 é a aproximação que adotamos, porque o porte do grupo não está na base. Daycoval, Pan, BMG e C6 não foram classificados pela Arko e seguem a regra por segmento.
  - **Impacto:** as demais instituições S2 e S3 também contam como grandes.
  - **Por que foi aceito:** o julgamento não pode depender do nome (regra 1).
  - **Com mais tempo:** trazer o porte do grupo de uma fonte pública, ligado ao CNPJ.

## Limitações a citar no README
- **Preços e proventos de FII vêm do Yahoo Finance**, que não é API oficial. 117 dos 613 fundos listados não existem lá e aparecem como "sem histórico de preço"; todos os que negociaram nos últimos três meses existem (D40).
- **O benchmark de FII é um ETF que replica o IFIX**, não o índice (D41).
- **Cadastro da B3:** a lista de FIIs, com ticker e CNPJ, vem de um serviço do site da B3 que não é uma API documentada. Se o formato mudar, a etapa do ETL falha com erro claro e a base fica com a última carga boa (D37).
- **Inquilinos e regiões do FII são aproximações** do informe trimestral (D39). Vacância acima de 50% não é exibida, mesmo quando é real.
- **Vencimento só com o ano:** o motor não recebe dia nem mês. Um título que já venceu no próprio ano corrente só é detectado quando a data completa é conhecida (D29, D43).
- **Imóvel rural por busca de texto:** a busca erra nos dois sentidos. Fazenda com outro nome não é marcada, e um galpão urbano chamado "Fazenda" é. Um falso positivo custa uma condição a mais, nunca uma reprovação sem o termo "Fiagro" (D35).
- **Debênture e outros créditos privados:** não há tabela de porte de empresas, então o emissor nunca é reconhecido e a resposta é "não recomenda" por falta de dados (D36).
- **Fundo de crédito privado é reconhecido só pelo nome:** quem tem crédito na carteira sem dizer isso na denominação não é pego (D53).
