# recomendador-de-ativos

## Limitações

- **Cadastro de FIIs da B3:** a lista de fundos, com ticker e CNPJ, vem do serviço usado pela página "Fundos listados" da B3, que não é uma API documentada. Se o formato mudar, a etapa `15_bronze_b3_fundos` falha com uma mensagem que diz o que mudou e onde ajustar, sem gravar nada. O app continua com os dados da última carga boa.

As outras limitações estão no fim de [docs/decisoes.md](docs/decisoes.md).
