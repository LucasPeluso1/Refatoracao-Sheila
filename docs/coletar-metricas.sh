#!/usr/bin/env bash
# Coleta as métricas de débito técnico do commonmark.py.
# Uso (na raiz do repositório, com o ambiente virtual ativo):
#   bash docs/coletar-metricas.sh docs/metricas-antes
#   bash docs/coletar-metricas.sh docs/metricas-depois
# Ferramentas: pip install radon lizard pylint coverage flake8 ; jscpd via npx (Node.js).
set -u
OUT="${1:?informe o diretório de saída, ex.: docs/metricas-depois}"
mkdir -p "$OUT"
strip_ansi() { sed -i 's/\x1b\[[0-9;]*m//g' "$1"; }

echo "== versões das ferramentas ==" > "$OUT/versoes.txt"
{ python --version; radon --version; lizard --version; pylint --version | head -1;
  coverage --version | head -1; flake8 --version; } >> "$OUT/versoes.txt" 2>&1
git log -1 --format='commit analisado: %H (%ad)' >> "$OUT/versoes.txt"

# 1. Testes (baseline funcional)
python commonmark/tests/run_spec_tests.py -np -s > "$OUT/spec-tests.txt" 2>&1; strip_ansi "$OUT/spec-tests.txt"
python -m commonmark.tests.unit_tests > "$OUT/unit-tests.txt" 2>&1
python -m commonmark.tests.rst_tests  > "$OUT/rst-tests.txt" 2>&1

# 2. Complexidade ciclomática e manutenibilidade (radon)
radon cc  commonmark -e 'commonmark/tests/*' -s -a > "$OUT/radon-cc.txt"
radon cc  commonmark -e 'commonmark/tests/*' -s -j > "$OUT/radon-cc.json"
radon mi  commonmark -e 'commonmark/tests/*' -s    > "$OUT/radon-mi.txt"
radon raw commonmark -e 'commonmark/tests/*' -s    > "$OUT/radon-raw.txt"
radon hal commonmark -e 'commonmark/tests/*'       > "$OUT/radon-hal.txt"

# 3. Lizard (NLOC, CCN, tokens, parâmetros); avisos com CCN > 10
lizard commonmark -x 'commonmark/tests/*'                > "$OUT/lizard.txt" 2>&1
lizard commonmark -x 'commonmark/tests/*' -w -C 10 -L 60 > "$OUT/lizard-warnings.txt" 2>&1
lizard commonmark -x 'commonmark/tests/*' --csv          > "$OUT/lizard.csv" 2>&1

# 4. Duplicação de código
pylint commonmark --ignore=tests --disable=all --enable=duplicate-code \
  --min-similarity-lines=4 > "$OUT/pylint-duplicate-code.txt" 2>&1
if command -v npx >/dev/null; then
  npx -y jscpd@4.0.5 commonmark --ignore "**/tests/**,**/entitytrans.py" \
    --min-lines 5 --min-tokens 40 --reporters console,json --output "$OUT/jscpd" \
    > "$OUT/jscpd.txt" 2>&1; strip_ansi "$OUT/jscpd.txt"
fi

# 5. Lint geral (code smells detectáveis estaticamente)
pylint commonmark --ignore=tests --disable=duplicate-code > "$OUT/pylint-full.txt" 2>&1
flake8 commonmark --statistics --count > "$OUT/flake8.txt" 2>&1

# 6. Cobertura: só a suíte da spec, e todas as suítes juntas
coverage erase
coverage run --branch --source=commonmark --omit='commonmark/tests/*' \
  commonmark/tests/run_spec_tests.py -np > /dev/null 2>&1
coverage report -m > "$OUT/coverage-spec.txt"
coverage json -q -o "$OUT/coverage-spec.json"
coverage run -a --branch --source=commonmark --omit='commonmark/tests/*' -m commonmark.tests.unit_tests > /dev/null 2>&1
coverage run -a --branch --source=commonmark --omit='commonmark/tests/*' -m commonmark.tests.rst_tests  > /dev/null 2>&1
coverage report -m > "$OUT/coverage-todas-suites.txt"
coverage erase
# Suíte completa do pytest (spec, golden master, CLI e unitários), se existir
if [ -d tests ]; then
  coverage run --branch --source=commonmark --omit='commonmark/tests/*' \
    -m pytest -q > "$OUT/pytest.txt" 2>&1
  coverage report -m > "$OUT/coverage-pytest.txt"
  coverage erase
fi

echo "Métricas gravadas em $OUT"
