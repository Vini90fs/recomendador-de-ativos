"""Cria arko.gold.auditoria, a tabela em que o app registra cada consulta. Roda uma vez, com a credencial do dono.

Fica fora do ETL, que regrava as tabelas dele inteiras. Sem argumento, só mostra o SQL; com --executar, cria a tabela.
A permissão do app é dada à parte (README)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DDL = """CREATE TABLE IF NOT EXISTS arko.gold.auditoria (
  consulta_id STRING NOT NULL COMMENT 'UUID gerado pelo app',
  consultado_em TIMESTAMP NOT NULL COMMENT 'Hora do servidor (current_timestamp) na gravação',
  entrada STRING NOT NULL COMMENT 'Texto digitado pelo usuário, como veio, cortado em 500 caracteres',
  status STRING NOT NULL COMMENT 'identificado | escolher | nao_identificado',
  caracteristicas STRING COMMENT 'JSON com as características usadas pelo motor, inclusive prazo e perfil informados',
  veredito STRING COMMENT 'Saída do motor; nulo quando não houve avaliação (status diferente de identificado)',
  objetivo STRING COMMENT 'Objetivo que o motor devolveu; nulo quando não recomenda',
  regras STRING COMMENT 'JSON: lista de {regra_id, secao, nome, efeito} de todas as regras que dispararam'
)
USING DELTA
COMMENT 'Uma linha por consulta feita no app. Guarda o texto digitado e é exibida na aba pública Auditoria. Fora do ETL.'
TBLPROPERTIES ('delta.appendOnly' = 'true')"""

if __name__ == "__main__":
    print(DDL)
    if "--executar" in sys.argv[1:]:
        from src.data.db import execute, query

        execute(DDL)
        print(query("DESCRIBE TABLE arko.gold.auditoria").to_string(index=False))
