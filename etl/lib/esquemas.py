"""Modelo das tabelas (Unity Catalog). Esquema explícito na gravação: nada depende de inferência de tipo."""

CATALOGO = "arko"

ESQUEMAS = {
    # ---------------- bronze: como veio, tudo texto + origem
    "bronze.bcb_sgs": (
        "codigo_sgs INT, indicador STRING, periodicidade STRING, data STRING, valor STRING, "
        "fonte_url STRING, ingerido_em TIMESTAMP",
        "SGS do Banco Central (CDI 12, Selic 11, IPCA 433), JSON da API como veio. valor em %."),
    "bronze.tesouro_precos_taxas": (
        "tipo_titulo STRING, data_vencimento STRING, data_base STRING, taxa_compra_manha STRING, "
        "taxa_venda_manha STRING, pu_compra_manha STRING, pu_venda_manha STRING, pu_base_manha STRING, "
        "fonte_url STRING, ingerido_em TIMESTAMP",
        "PrecoTaxaTesouroDireto.csv (Tesouro Transparente) como veio; colunas renomeadas para snake_case."),
    "bronze.cvm_registro_fundo": (
        "id_registro_fundo STRING, cnpj_fundo STRING, data_constituicao STRING, situacao STRING, "
        "cnpj_administrador STRING, administrador STRING, tipo_pessoa_gestor STRING, cpf_cnpj_gestor STRING, "
        "gestor STRING, fonte_url STRING, ingerido_em TIMESTAMP",
        "registro_fundo.csv (CVM, RCVM 175): colunas usadas, valores como vieram."),
    "bronze.cvm_registro_classe": (
        "id_registro_fundo STRING, id_registro_classe STRING, cnpj_classe STRING, data_registro STRING, "
        "data_constituicao STRING, tipo_classe STRING, denominacao_social STRING, situacao STRING, "
        "classificacao STRING, indicador_desempenho STRING, classe_cotas STRING, classificacao_anbima STRING, "
        "forma_condominio STRING, exclusivo STRING, publico_alvo STRING, fonte_url STRING, ingerido_em "
        "TIMESTAMP",
        "registro_classe.csv (CVM, RCVM 175): colunas usadas, valores como vieram."),
    "bronze.cvm_registro_subclasse": (
        "id_registro_classe STRING, id_subclasse STRING, denominacao_social STRING, situacao STRING, "
        "forma_condominio STRING, exclusivo STRING, publico_alvo STRING, fonte_url STRING, ingerido_em "
        "TIMESTAMP",
        "registro_subclasse.csv (CVM, RCVM 175): colunas usadas, valores como vieram."),
    "bronze.cvm_extrato": (
        "cnpj_fundo_classe STRING, dt_comptc STRING, qt_dia_conversao_cota STRING, qt_dia_resgate_cotas "
        "STRING, qt_dia_pagto_resgate STRING, tp_dia_pagto_resgate STRING, fonte_url STRING, ingerido_em "
        "TIMESTAMP",
        "extrato_fi.csv (CVM): prazos de resgate por fundo, valores como vieram."),
    "bronze.cvm_informe_diario": (
        "mes STRING, tp_fundo_classe STRING, cnpj_fundo_classe STRING, id_subclasse STRING, dt_comptc STRING, vl_quota STRING, "
        "vl_patrim_liq STRING, nr_cotst STRING, fonte_url STRING, ingerido_em TIMESTAMP",
        "Informe diário de fundos (CVM), últimos meses, só fundos do universo (decisoes.md D21), valores como vieram."),
    "bronze.bcb_instituicoes": (
        "cnpj_raiz STRING, ano_mes STRING, nome STRING, tipo_instituicao STRING, segmento STRING, "
        "cod_conglomerado STRING, situacao STRING, fonte_url STRING, ingerido_em TIMESTAMP",
        "IfDataCadastro (API Olinda do BCB), trimestre mais recente publicado: colunas usadas, valores como vieram."),
    "bronze.b3_fundos_listados": (
        "categoria STRING, id_b3 STRING, sigla STRING, ticker STRING, cnpj STRING, nome STRING, nome_pregao "
        "STRING, classificacao STRING, fonte_url STRING, ingerido_em TIMESTAMP",
        "Fundos listados na B3 (FII, Fiagro, FI-Infra), como vieram do serviço da página de fundos listados (D37)."),
    "bronze.cvm_fii_mensal_geral": (
        "cnpj_fundo_classe STRING, data_referencia STRING, versao STRING, nome_fundo_classe STRING, "
        "data_funcionamento STRING, publico_alvo STRING, codigo_isin STRING, segmento_atuacao STRING, tipo_gestao "
        "STRING, nome_administrador STRING, cnpj_administrador STRING, fonte_url STRING, ingerido_em TIMESTAMP",
        "inf_mensal_fii_geral_AAAA.csv (CVM, informe mensal de FII), ano corrente e anterior: colunas usadas, como vieram."),
    "bronze.cvm_fii_mensal_complemento": (
        "cnpj_fundo_classe STRING, data_referencia STRING, versao STRING, total_numero_cotistas STRING, "
        "patrimonio_liquido STRING, cotas_emitidas STRING, valor_patrimonial_cotas STRING, "
        "percentual_dividend_yield_mes STRING, fonte_url STRING, ingerido_em TIMESTAMP",
        "inf_mensal_fii_complemento_AAAA.csv (CVM, informe mensal de FII), ano corrente e anterior: colunas usadas, como vieram."),
    "bronze.cvm_fii_mensal_ativo": (
        "cnpj_fundo_classe STRING, data_referencia STRING, versao STRING, total_investido STRING, "
        "imoveis_renda_acabados STRING, terrenos STRING, imoveis_renda_construcao STRING, imoveis_venda_construcao "
        "STRING, cri STRING, cri_cra STRING, letras_hipotecarias STRING, lci STRING, lci_lca STRING, lig STRING, "
        "debentures STRING, cedulas_debentures STRING, fii STRING, fonte_url STRING, ingerido_em TIMESTAMP",
        "inf_mensal_fii_ativo_passivo_AAAA.csv (CVM, informe mensal de FII), ano corrente e anterior: colunas usadas, como vieram."),
    "bronze.cvm_fii_trimestral_geral": (
        "cnpj_fundo_classe STRING, data_referencia STRING, versao STRING, fonte_url STRING, ingerido_em TIMESTAMP",
        "inf_trimestral_fii_geral_AAAA.csv (CVM, informe trimestral de FII), ano corrente e anterior: colunas usadas, como vieram."),
    "bronze.cvm_fii_trimestral_imovel": (
        "cnpj_fundo_classe STRING, data_referencia STRING, versao STRING, classe STRING, nome_imovel STRING, "
        "endereco STRING, area STRING, outras_caracteristicas_relevantes STRING, percentual_vacancia STRING, "
        "fonte_url STRING, ingerido_em TIMESTAMP",
        "inf_trimestral_fii_imovel_AAAA.csv (CVM, informe trimestral de FII), ano corrente e anterior: colunas usadas, como vieram."),
    "bronze.cvm_fii_trimestral_inquilino": (
        "cnpj_fundo_classe STRING, data_referencia STRING, versao STRING, nome_imovel STRING, setor_atuacao "
        "STRING, percentual_receita_imovel STRING, percentual_receitas_fii STRING, fonte_url STRING, ingerido_em "
        "TIMESTAMP",
        "inf_trimestral_fii_imovel_renda_acabado_inquilino_AAAA.csv (CVM, informe trimestral de FII), ano corrente e anterior: colunas usadas, como vieram."),
    "bronze.cvm_fii_trimestral_ativo": (
        "cnpj_fundo_classe STRING, data_referencia STRING, versao STRING, tipo STRING, emissor STRING, "
        "cnpj_emissor STRING, fonte_url STRING, ingerido_em TIMESTAMP",
        "inf_trimestral_fii_ativo_AAAA.csv (CVM, informe trimestral de FII), ano corrente e anterior: colunas usadas, como vieram."),
    "bronze.yahoo_simbolos": (
        "simbolo STRING, origem STRING, chave STRING, resultado STRING, motivo STRING, pregoes INT, "
        "fonte_url STRING, ingerido_em TIMESTAMP",
        "Um símbolo pedido ao Yahoo por linha (FIIs de bronze.b3_fundos_listados e ref_benchmarks.csv), com o resultado e o motivo (D40)."),
    "bronze.yahoo_precos": (
        "simbolo STRING, data DATE, fechamento DOUBLE, fechamento_ajustado DOUBLE, volume DOUBLE",
        "Pregões dos últimos 37 meses no Yahoo. fechamento já vem ajustado por desdobramento; fechamento_ajustado, também por provento."),
    "bronze.yahoo_eventos": (
        "simbolo STRING, data DATE, evento STRING, valor DOUBLE",
        "Proventos (valor por cota, data ex) e desdobramentos (proporção) do Yahoo."),
    # ---------------- silver: tipado, deduplicado
    "silver.indicadores": (
        "indicador STRING, periodicidade STRING, data DATE, valor DOUBLE",
        "CDI/Selic (variação diária) e IPCA (variação mensal, data = 1º dia do mês) como fração. "
        "Chave: indicador, data."),
    "silver.tesouro_precos_taxas": (
        "tipo_titulo STRING, vencimento DATE, data_base DATE, taxa_compra DOUBLE, taxa_venda DOUBLE, "
        "pu_compra DOUBLE, pu_venda DOUBLE, pu_base DOUBLE",
        "Preços e taxas do Tesouro Direto, taxas como fração. pu_compra = 0 indica título fora de oferta. "
        "Chave: tipo_titulo, vencimento, data_base."),
    "silver.fundos_cadastro": (
        "fundo_id STRING, cnpj STRING, id_subclasse STRING, nome STRING, nome_busca STRING, classe_cvm "
        "STRING, classe_anbima STRING, classe_fundo STRING, classe_fundo_origem STRING, eh_fic BOOLEAN, "
        "publico_alvo STRING, condominio STRING, indicador_desempenho STRING, data_constituicao DATE, "
        "liquidez_dias INT, liquidez_tipo_dia STRING, data_extrato DATE, cnpj_administrador STRING, "
        "administrador STRING, cnpj_gestor STRING, gestor STRING",
        "Fundos do universo (decisoes.md D21), uma linha por CNPJ ou CNPJ + subclasse. classe_fundo_origem = denominacao quando DI veio do nome (D23). Chave: fundo_id."),
    "silver.fundos_informe": (
        "fundo_id STRING, data DATE, cota DOUBLE, patrimonio DOUBLE, cotistas DOUBLE",
        "Cota, patrimônio e cotistas por dia. Pode ter cota zerada (fica fora da gold). Chave: fundo_id, data."),
    "silver.emissores": (
        "cnpj_raiz STRING, nome STRING, nome_busca STRING, emissor_segmento STRING, tipo_instituicao STRING, "
        "cod_conglomerado STRING, ano_mes STRING",
        "Instituições ativas no BCB com o segmento prudencial (S1 a S5; nulo quando o BCB não informa). Chave: cnpj_raiz."),
    "silver.fii": (
        "ticker STRING, cnpj STRING, nome STRING, nome_cvm STRING, categoria_b3 STRING, classificacao_b3 STRING, "
        "pct_tijolo DOUBLE, pct_desenvolvimento DOUBLE, pct_papel DOUBLE, pct_cotas_fii DOUBLE, fiis_na_carteira "
        "INT, segmento_cvm STRING, publico_alvo STRING, administrador STRING, cotistas DOUBLE, patrimonio DOUBLE, "
        "valor_patrimonial_cota DOUBLE, data_funcionamento DATE, data_informe_mensal DATE, data_informe_trimestral "
        "DATE",
        "Um fundo listado na B3 por linha, com o último informe da CVM. pct_*: fração do total investido. Chave: ticker."),
    "silver.fii_imoveis": (
        "cnpj STRING, nome_imovel STRING, endereco STRING, uf STRING, area DOUBLE, vacancia DOUBLE",
        "Imóveis de renda prontos do último informe trimestral. uf nula = endereço ilegível."),
    "silver.fii_inquilinos": (
        "cnpj STRING, nome_imovel STRING, setor STRING, receita_imovel DOUBLE",
        "Linhas de inquilino do último informe trimestral, sem as vagas e as do modelo em branco. A CVM não dá o nome do inquilino."),
    "silver.fii_precos": (
        "ticker STRING, data DATE, fechamento DOUBLE, fechamento_ajustado DOUBLE, volume DOUBLE",
        "Pregões dos FIIs listados, sem os de erro de escala. fechamento_ajustado recalculado com os proventos (D40). Volume zero: o Yahoo repete o último preço em dia sem negócio. Chave: ticker, data."),
    "silver.fii_proventos": (
        "ticker STRING, data_ex DATE, valor DOUBLE",
        "Proventos por cota pela data ex, ajustados por desdobramento. Inclui amortização e pagamento extraordinário."),
    "silver.fii_dy": (
        "ticker STRING, data_ref DATE, data_preco DATE, preco DOUBLE, data_ultimo_negocio DATE, proventos_12m DOUBLE, "
        "pagamentos_12m INT, dy_12m DOUBLE, motivo_nulo STRING, comparacao_fim DATE, dy_patrimonial DOUBLE, dy_cvm DOUBLE, "
        "comparacao_motivo STRING",
        "dy_12m = proventos de 12 meses sobre o último preço (o da resposta). dy_patrimonial e dy_cvm só conferem a fonte, sobre a cota patrimonial (D40)."),
    # ---------------- gold: pronto para o app
    "gold.benchmarks": (
        "benchmark STRING, periodicidade STRING, data DATE, variacao DOUBLE, indice_acumulado DOUBLE",
        "Séries de benchmark desde data_inicio. indice_acumulado = prod(1 + variacao), para o gráfico. "
        "Chave: benchmark, data."),
    "gold.benchmark_rentabilidade": (
        "benchmark STRING, janela_meses INT, data_ref DATE, data_inicio DATE, rentabilidade DOUBLE",
        "Rentabilidade acumulada de cada benchmark em 12/24/36 meses até o último dado."),
    "gold.benchmarks_mercado": (
        "benchmark STRING, periodicidade STRING, data DATE, variacao DOUBLE, indice_acumulado DOUBLE",
        "Benchmarks de mercado (ref_benchmarks.csv), no formato de gold.benchmarks e em tabela própria, sem depender do SGS (D41)."),
    "gold.benchmark_mercado_rentabilidade": (
        "benchmark STRING, janela_meses INT, data_ref DATE, data_inicio DATE, rentabilidade DOUBLE",
        "Rentabilidade dos benchmarks de mercado em 12/24/36 meses, com proventos reinvestidos (D41)."),
    "gold.tesouro_titulos": (
        "titulo STRING, tipo_titulo STRING, tipo STRING, classe STRING, emissor STRING, emissor_segmento STRING, "
        "isento_ir BOOLEAN, indexador STRING, vencimento DATE, vencimento_ano INT, data_ref DATE, "
        "taxa_compra DOUBLE, taxa_venda DOUBLE, pu_compra DOUBLE, pu_venda DOUBLE, pu_base DOUBLE, "
        "ativo BOOLEAN, em_oferta BOOLEAN, paga_cupom BOOLEAN, benchmark STRING",
        "Um título por linha (negociado desde data_inicio) com a cotação mais recente e as características do motor. "
        "ativo = aparece na última data_base. Chave: titulo."),
    "gold.tesouro_historico": (
        "titulo STRING, tipo_titulo STRING, indexador STRING, vencimento DATE, data_base DATE, taxa_compra DOUBLE, "
        "taxa_venda DOUBLE, pu_compra DOUBLE, pu_venda DOUBLE, pu_base DOUBLE",
        "Histórico diário de taxa e PU por título desde data_inicio (inclui títulos com cupom). Chave: titulo, data_base."),
    "gold.tesouro_rentabilidade": (
        "titulo STRING, tipo_titulo STRING, vencimento DATE, janela_meses INT, data_ref DATE, data_inicio DATE, "
        "rentabilidade DOUBLE, benchmark STRING, rentabilidade_benchmark DOUBLE, motivo_nulo STRING",
        "Variação do PU base em 12/24/36 meses por título ativo e do benchmark em janela de mesmo tamanho (IPCA: meses cheios até o último publicado). "
        "Null com motivo_nulo = paga_cupom (decisoes.md D17), historico_insuficiente ou buraco_no_inicio_da_janela."),
    "gold.fundos": (
        "fundo_id STRING, cnpj STRING, id_subclasse STRING, nome STRING, nome_busca STRING, classe STRING, "
        "classe_fundo STRING, classe_fundo_origem STRING, classe_cvm STRING, classe_anbima STRING, eh_fic "
        "BOOLEAN, publico_alvo STRING, condominio STRING, liquidez_dias INT, liquidez_tipo_dia STRING, "
        "data_extrato DATE, data_constituicao DATE, historico_anos DOUBLE, rentab_vs_cdi_12m DOUBLE, "
        "emissor_segmento STRING, cnpj_administrador STRING, administrador STRING, cnpj_gestor STRING, gestor "
        "STRING, gestor_segmento STRING, indicador_desempenho STRING, data_ref DATE, cota DOUBLE, patrimonio DOUBLE, cotistas DOUBLE",
        "Um fundo por linha, com as características do motor e a última cota. liquidez_dias vale na data_extrato. emissor_segmento é o do administrador no BCB (D27); gestor_segmento, o do gestor. Chave: fundo_id."),
    "gold.fundos_historico": (
        "fundo_id STRING, data DATE, cota DOUBLE, patrimonio DOUBLE, cotistas DOUBLE",
        "Histórico diário de cota (sempre > 0), patrimônio e cotistas. Chave: fundo_id, data."),
    "gold.fundos_rentabilidade": (
        "fundo_id STRING, janela_meses INT, data_ref DATE, data_inicio DATE, rentabilidade DOUBLE, benchmark "
        "STRING, rentabilidade_benchmark DOUBLE, pct_benchmark DOUBLE, motivo_nulo STRING",
        "Rentabilidade em 12/24/36 meses e % do CDI entre as mesmas datas (D26). Null com motivo_nulo = sem_cotas, cota_desatualizada, historico_insuficiente, buraco_no_inicio_da_janela ou salto_de_cota."),
    "gold.fii": (
        "ticker STRING, cnpj STRING, nome STRING, nome_busca STRING, classe STRING, tipo_fii STRING, tipo_motivo "
        "STRING, categoria_b3 STRING, classificacao_b3 STRING, pct_tijolo DOUBLE, pct_desenvolvimento DOUBLE, "
        "pct_papel DOUBLE, pct_cotas_fii DOUBLE, fiis_na_carteira INT, n_imoveis INT, n_inquilinos INT, n_regioes "
        "INT, ufs_lidas INT, imoveis_sem_uf INT, pct_imoveis_rurais DOUBLE, vacancia DOUBLE, segmento_cvm STRING, "
        "publico_alvo STRING, administrador STRING, cotistas DOUBLE, patrimonio DOUBLE, valor_patrimonial_cota "
        "DOUBLE, data_funcionamento DATE, data_informe_mensal DATE, data_informe_trimestral DATE, preco DOUBLE, "
        "data_ultimo_negocio DATE, proventos_12m DOUBLE, dy_12m DOUBLE, dy_motivo_nulo STRING, dy_aviso STRING",
        "Um FII, Fiagro ou FI-Infra listado por linha, com as características do motor. tipo_motivo: de onde veio o tipo (D35, D38). n_inquilinos é aproximação; n_regioes conta as UFs lidas (D39). dy_12m é sobre o preço (D40); dy_aviso é texto para a tela e não entra em regra (D42). Chave: ticker."),
    "gold.fii_rentabilidade": (
        "ticker STRING, janela_meses INT, data_ref DATE, data_inicio DATE, rentabilidade DOUBLE, benchmark STRING, "
        "rentabilidade_benchmark DOUBLE, motivo_nulo STRING",
        "Rentabilidade em 12/24/36 meses com proventos reinvestidos e o benchmark entre as mesmas datas (D42). Nula sempre com motivo_nulo. Chave: ticker, janela_meses."),
    "gold.ref_emissores": (
        "cnpj_raiz STRING, nome STRING, nome_busca STRING, aliases STRING, emissor_segmento STRING, "
        "tipo_instituicao STRING, cod_conglomerado STRING, ano_mes STRING",
        "Instituição -> segmento prudencial do BCB (D27, D36). aliases: nomes comerciais separados por |, de "
        "etl/seeds/ref_emissores_aliases.csv. ano_mes: posição do cadastro. Chave: cnpj_raiz."),
    "gold.ref_termos_busca": (
        "termo STRING, expansao STRING",
        "Abreviações e termos genéricos da busca por nome. Fonte de verdade: etl/seeds/ref_termos_busca.csv."),
    "gold.regras": (
        "regra_id STRING, secao STRING, nome STRING, classe_alvo STRING, condicao STRING, efeito STRING, "
        "objetivo STRING, mensagem STRING, alternativa STRING, prioridade INT, ativa BOOLEAN",
        "Regras da filosofia (seção 5 do CLAUDE.md). Fonte de verdade: etl/seeds/regras.csv (decisoes.md D15)."),
    "gold.parametros": (
        "chave STRING, valor STRING, tipo STRING, descricao STRING",
        "Limites e listas usados pelas regras. Fonte de verdade: etl/seeds/parametros.csv (decisoes.md D15)."),
    "gold.dq_checks": (
        "tabela STRING, checagem STRING, resultado STRING, detalhe STRING, valor DOUBLE, verificado_em TIMESTAMP",
        "Checagens de qualidade do ETL (OK | AVISO | FALHA), última execução de cada tabela (decisoes.md D18)."),
}


def nome_completo(tabela: str) -> str:
    return f"{CATALOGO}.{tabela}"
