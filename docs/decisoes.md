# Decisões e conflitos da filosofia

Cada decisão cita a seção do enunciado, a alternativa descartada e o motivo.
As regras citadas estão em `etl/seeds/regras.csv` (viram `gold.regras`) e os limites
em `etl/seeds/parametros.csv` (viram `gold.parametros`).

## Fase 1: motor de regras (11/12/2026, aprovadas pelo usuário)

### D1. Fundo DI D+0 para a reserva × piso de 100% do CDI (4.2 × 4.4) — conflito
- **Conflito:** a 4.2 aceita fundo DI D+0 de instituição grande para a reserva. A 4.4 reprova fundo de renda fixa que entrega 100% do CDI ou menos, e quase todo fundo DI rende abaixo de 100% depois da taxa.
- **Decisão:** a regra específica vence a geral. Fundo DI D+0 de instituição grande vale para a reserva (`R42_RESERVA_FUNDO_DI`) mesmo abaixo do CDI. O piso (`R44_PISO_CDI`) vale para os outros fundos de renda fixa e para fundos DI que não sejam D+0 de instituição grande (condição `nao` sobre o caso da reserva).
- **Descartada:** aplicar o piso a todos os fundos DI. **Motivo:** a 4.2 nunca se aplicaria na prática e a reserva só poderia ser feita por CDB, contrariando o texto.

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
- **Descartada:** aceitar o Tesouro Selic na reserva por ser título de governo. **Motivo:** a 4.2 fecha a lista ("fica em fundo DI … ou em CDB …"), e ampliar seria decidir pela casa.

### D10. Dado ausente (P7)
- **Critério, mantido e agora explícito:**
  - dado ausente nunca gera "recomenda" pleno;
  - **risco de crédito ausente** (segmento do emissor bancário ou porte do emissor de crédito privado) dá "não recomenda";
  - **dado de caracterização ausente** (vencimento, indexador, taxa de isento, rentabilidade ou histórico de fundo, diversificação de FII) dá "recomenda com condição";
  - a mensagem sempre começa com "Não encontrei dados de X na base".
- **Regras derivadas que aplicam o critério:** `R43_FGC_EMISSOR_SEM_DADOS`, `R43_CREDITO_PRIVADO_SEM_DADOS`, `R43_VENCIMENTO_AUSENTE`, `R43_INDEXADOR_AUSENTE`, `R43_ISENTO_SEM_TAXA`, `R44_FUNDO_SEM_DADOS`, `R45_DIVERSIFICACAO_NAO_VERIFICADA`.
- **Garantia:** dois testes de integridade dos seeds. Toda regra com `is_null` na condição tem mensagem "Não encontrei dados…" e nunca tem efeito `recomenda`.
- **Descartada:** tratar todo dado ausente como "não recomenda". **Motivo:** isso puniria ativos bons só porque o ETL ou o texto não trouxeram um campo descritivo. O risco de crédito é a exceção, porque a 4.3 só aceita emissor comprovadamente grande.
- **Lacunas encontradas ao aplicar o critério:** antes desta correção, um CDB sem indexador e um isento sem taxa saíam "recomenda" pleno, e um título sem vencimento caía em "sem regra aplicável". Os três agora dão "recomenda com condição".

## Decisões de implementação (consequências do contrato, para revisão)

- **Emissor fora da base = não é banco grande** (`R43_FGC_NAO_E_CARTA_BRANCA` dispara com `emissor_segmento` nulo). A filosofia aceita só bancos grandes, e um emissor não identificado não prova o porte. A mensagem diz "segmento: não informado". O mesmo vale para crédito privado sem segmento.
- **Prazo do IR por ano:** `prazo_dias = anos_ate_vencimento × 365`, porque a entrada costuma trazer só o ano. Um título que vence no ano seguinte cai na faixa de 17,5%.
- **Equivalente bruto só para isentos com `percentual_cdi`.** Isentos prefixados ou IPCA+ já são barrados por D3 quando são bancários, e a função `equivalente_bruto` aceita qualquer taxa se a Fase 5 precisar.
- **Regras de carteira** (ordem de alocação 4.1, 70/30 4.1, 40/40/20 4.3, um vencimento por ano 4.3, levar ao vencimento 4.3, ≥ 50% em tijolo 4.5): o motor avalia um ativo, não uma carteira. Por isso elas entram como texto da condição ou da mensagem nas regras da classe (`R43_VARAL`, `R43_IPCA_LONGO_PRAZO`, `R45_MINIMO_TIJOLO`, `R46_FILTROS_ACAO`), não como bloqueio.
- **FII de papel e de infraestrutura** recomendam com condição (≥ 50% em tijolo na carteira). O multi-multi-multi é aplicado só a FII de tijolo. FII híbrido ou de tipo desconhecido não tem regra própria e cai em `sem_regra_aplicavel`, exceto pela regra de inquilino único.
- **Ação sempre recomenda com condição** (`R46_FILTROS_ACAO`). Os três filtros (qualidade do ativo, da gestão e preço) não têm limite numérico no enunciado. Inventar um P/L ou ROE de corte seria decidir por conta própria.
- **Tesouro Selic** entra no varal como qualquer título público. A frase "pós entra por CDB" foi lida como restrição a títulos bancários (D3), não como proibição do Tesouro Selic.
- **Escada de liquidez (4.4):** para prazo de 2 anos ou mais, nenhuma liquidez é barrada. "Menos liquidez" é permissão, não exigência. Nesse caso a regra que se aplica é "prefere-se renda fixa direta" (`R44_PREFERE_RF_DIRETA`).

## Fora desta fase

- **Exceção da 4.4** ("fundo só é melhor que o ativo direto para valor financeiro pequeno ou ativo que pessoa física não compra direto, ex.: FIDC"): não implementada. O motor não recebe o valor a investir, e não há classe FIDC tratada. Fundo de renda fixa para prazo de 2 anos ou mais recebe só a condição de comparar com renda fixa direta (`R44_PREFERE_RF_DIRETA`).
- **Previdência e dólar (4.1, ordem de alocação):** sem classe nem regra. Caem em `sem_regra_aplicavel`.
- **Filtros quantitativos de ação (4.6):** ver acima.
