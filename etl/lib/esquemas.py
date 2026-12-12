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
    # ---------------- gold: pronto para o app
    "gold.benchmarks": (
        "benchmark STRING, periodicidade STRING, data DATE, variacao DOUBLE, indice_acumulado DOUBLE",
        "Séries de benchmark desde data_inicio. indice_acumulado = prod(1 + variacao), para o gráfico. "
        "Chave: benchmark, data."),
    "gold.benchmark_rentabilidade": (
        "benchmark STRING, janela_meses INT, data_ref DATE, data_inicio DATE, rentabilidade DOUBLE",
        "Rentabilidade acumulada de cada benchmark em 12/24/36 meses até o último dado."),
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
