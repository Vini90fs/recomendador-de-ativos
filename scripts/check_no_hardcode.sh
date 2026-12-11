#!/usr/bin/env bash
# Falha (exit 1) se encontrar nome de ativo ou de emissor no motor de regras ou no parser.
# Regra inviolável 1 do CLAUDE.md: o julgamento usa só características, nunca o nome do ativo.
# Esta é a ÚNICA lista de nomes do repositório, e existe apenas para detectar violações.
set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ALVOS=()
for d in src/engine src/parser; do [ -d "$ROOT/$d" ] && ALVOS+=("$ROOT/$d"); done
if [ ${#ALVOS[@]} -eq 0 ]; then echo "check_no_hardcode: nenhuma pasta-alvo encontrada"; exit 0; fi

FALHOU=0
checar() {  # $1 = descrição, $2 = regex estendida, $3 = flags extras do grep
  local saida
  saida=$(grep -rnE $3 --include='*.py' --include='*.json' --include='*.yaml' --include='*.yml' \
          -- "$2" "${ALVOS[@]}" 2>/dev/null)
  if [ -n "$saida" ]; then
    echo "FALHA [$1]:"; echo "$saida" | sed "s|$ROOT/||"; echo; FALHOU=1
  fi
}

# Ticker de ação/FII/ETF da B3: 4 letras + 1 ou 2 dígitos (PETR4, HGLG11, BOVA11).
checar "ticker B3" '\b[A-Z]{4}[0-9]{1,2}\b' ""
# Índices/tickers estilo Yahoo (^BVSP, XXXX3.SA).
checar "ticker Yahoo" '(\^[A-Z]{3,}|\b[A-Z]{4}[0-9]{1,2}\.SA\b)' ""
# Título público específico (ex.: "Tesouro IPCA+ 2035"): o ano tem de vir de gold.parametros.
checar "titulo especifico" 'tesouro[^"'"'"'\n]{0,25}(19|20)[0-9]{2}' "-i"
# CNPJ escrito no código.
checar "CNPJ" '[0-9]{2}\.?[0-9]{3}\.?[0-9]{3}/?[0-9]{4}-?[0-9]{2}' ""
# Nomes de bancos, gestoras e corretoras.
BANCOS='itau|itaú|bradesco|santander|nubank|btg|pactual|caixa econ|banco do brasil|\bbb\b|\binter\b|banco inter|\bxp\b|\bc6\b|safra|sicoob|sicredi|banrisul|daycoval|\bpan\b|original|modal|mercado pago|picpay|agibank|bmg|\babc brasil|votorantim|\bbv\b|rabobank|citibank|\bciti\b|j\.?p\.? ?morgan|credit suisse|\bubs\b|kinea|vinci|verde asset|\bspx\b|legacy|kapitalo|ibiuna'
checar "nome de instituicao" "$BANCOS" "-i"

if [ $FALHOU -eq 1 ]; then echo "check_no_hardcode: REPROVADO"; exit 1; fi
echo "check_no_hardcode: OK (${ALVOS[*]#$ROOT/})"
exit 0
