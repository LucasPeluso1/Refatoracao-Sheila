# 03 — Plano de refatoração

> Etapa 3 do trabalho. Baseado no diagnóstico ([02-diagnostico.md](02-diagnostico.md)).
> Restrição de escopo: uma pessoa, dentro do prazo da disciplina. O plano **não** pretende refatorar o projeto inteiro. Ele prioriza o que mais move as métricas e o que rende bons exemplos "antes vs. depois" para o relatório.

## 1. Princípios

1. **Comportamento preservado.** Toda refatoração é uma transformação que mantém o comportamento observável (Fowler). A suíte da spec (649 exemplos) precisa continuar 649/649 depois de **cada** commit.
2. **Passos pequenos e verificáveis.** Um commit por refatoração do catálogo (ex.: "Extrair Função `_match_open_containers`"), com a suíte rodando antes e depois. Isso também gera os trechos "antes vs. depois" do relatório.
3. **Refatoração separada de correção.** Os defeitos D1–D9 do diagnóstico são mudanças de comportamento. Cada um entra em commit próprio, com um teste que falha antes e passa depois (TDD). Nunca no mesmo commit de uma refatoração.
4. **Primeiro cercar, depois mexer** (Feathers). Antes de alterar um módulo, garantir testes que fixem o comportamento atual dele, inclusive nas saídas que a spec não cobre (RST, JSON, CLI).
5. **API pública estável.** `commonmark()`, `Parser`, `HtmlRenderer`, `ReStructuredTextRenderer`, `dumpAST`, `dumpJSON` e os atributos de `Node` continuam funcionando. Renomeações públicas ganham *alias* depreciado.

## 2. Estratégia de testes

### 2.1 Testes de caracterização (Feathers)

| Rede | O que fixa | Como |
|---|---|---|
| **Suíte da spec CommonMark 0.29** | Saída HTML de 649 entradas; cobre 98% de `blocks.py` e 90% de `inlines.py` | Já existe (`commonmark/tests/run_spec_tests.py`). Será integrada ao pytest como teste parametrizado (`tests/test_spec.py`), um caso por exemplo, para aparecer no CI e na cobertura |
| **Golden master de saídas secundárias** | Saída RST, JSON (`dumpJSON`) e texto (`dumpAST`) de um corpus fixo | Script que, **na versão legada** (tag `v-legado`), gera arquivos `tests/golden/*.rst/.json/.txt` a partir dos 649 exemplos + `commonmark/tests/test.md`. Um teste compara a saída atual com esses arquivos. Fixa o comportamento atual, inclusive defeitos conhecidos, que serão "descongelados" de propósito quando forem corrigidos |
| **CLI** | Comando `cmark` com `-a`, `-aj` e `-o` | Testes com `subprocess` sobre `commonmark/tests/test.md` |
| **Testes existentes** | `unit_tests.py` (15) e `rst_tests.py` (13) | Passam a rodar no pytest e no CI; o `rst_tests.py` hoje não roda em lugar nenhum |

Regra prática de Feathers aplicada: o teste de caracterização descreve **o que o código faz**, não o que deveria fazer. O defeito D5 (JSON achatado), por exemplo, fica congelado no golden master até a etapa que o corrige. Nessa etapa o golden é regenerado e a diferença aparece explicitamente no PR.

### 2.2 Testes unitários novos

Escritos em pytest, em `tests/`, organizados por etapa (ver seção 3). Servem para cobrir a unidade extraída (as funções novas ficam testáveis isoladamente, o que é um dos ganhos da refatoração) e para documentar e corrigir os defeitos D1–D9.

### 2.3 Medição

Ao fim de cada etapa: `bash docs/coletar-metricas.sh docs/metricas-depois`, comparar com `docs/metricas-antes/` e registrar no PR a variação de CC, MI, NLOC e cobertura das funções afetadas.

## 3. Etapas (ordem de prioridade)

### Etapa 0 — Preparação da rede de segurança (pré-requisito, pequena)

Branch `refactor/00-rede-de-seguranca`.

- Adicionar `pytest` e `pytest-cov` como dependências de teste.
- `tests/test_spec.py`: adaptar o *runner* da spec para pytest parametrizado, resolvendo `spec.txt` por caminho absoluto.
- Gerar o golden master (RST/JSON/AST) a partir da tag `v-legado` e criar `tests/test_golden.py`.
- `tests/test_cli.py`: caracterização do `cmark`.
- Workflow mínimo do GitHub Actions (`.github/workflows/testes.yml`) rodando pytest em Python 3.10–3.13. Sem isso não há como exigir "spec passando antes do merge".
- **Sem mudanças no código de produção.**

### Etapa 1 — Parser de blocos (`blocks.py`) — maior prioridade

Motivo: arquivo com o pior MI (6,85, rank C) e a função mais complexa do projeto.

| Alvo | Refatorações | Meta de métrica |
|---|---|---|
| `Parser.incorporate_line` (CC 36) | Extrair Função: `_match_open_containers()`, `_open_new_blocks()`, `_add_text_to_container()`, `_propagate_last_line_blank()`; Decompor Condicional | CC ≤ 10 em cada função resultante |
| Códigos 0/1/2 | Substituir Literal Mágico por `enum.IntEnum` (`BlockContinue`, `BlockStart`). Por ser `IntEnum`, é compatível com o valor antigo | Elimina o comentário-contrato de `blocks.py:418-424` |
| `CodeBlock.continue_` (CC 11) | Extrair Função `_continue_fenced`/`_continue_indented`; extrair `_is_closing_fence` | CC ≤ 5 |
| `parse_list_marker` (CC 18) | Extrair Função `_match_list_marker` e `_compute_padding`; Mover Função para `Parser` | CC ≤ 8 |
| Laço de referências duplicado | Extrair Função `_consume_reference_definitions(parser, block)`, usada por `Paragraph.finalize` e `setext_heading` | Remove a duplicação semântica |
| `Parser.blocks` por reflexão | Substituir por dicionário explícito tipo → classe | Remove o *monkey patch* de `blocks.py:905-908` |
| `options={}` em `Parser.__init__` | `options=None` | Elimina W0102 |

Testes unitários novos: um teste por `continue_` (citação, item, código cercado e indentado, HTML, parágrafo) verificando o valor do `Enum` e o avanço de `offset`/`column`; testes de `parse_list_marker` para marcador com tab, com 5+ espaços, item vazio e lista ordenada interrompendo parágrafo; testes de `_consume_reference_definitions`.

Exemplo "antes vs. depois" esperado: o laço principal de `incorporate_line` reduzido a três chamadas nomeadas.

### Etapa 2 — Parser de inlines (`inlines.py`)

Motivo: três das cinco funções mais complexas, dois defeitos confirmados (D1 e D2).

| Alvo | Refatorações | Meta |
|---|---|---|
| **D1** (`inlines.py:803`) | Teste que falha → correção `title = ''` | Comportamento conforme o commonmark.js |
| `parseInline` (CC 17) | Substituir Condicional por tabela de despacho (`self._handlers = {'\n': self.parseNewline, ...}`) | CC ≈ 3 |
| `processEmphasis` (CC 33) | Substituir Registro por Classe (`Delimiter` como `dataclass`); Extrair Função `_find_opener`, `_build_emphasis_node`, `_close_quote`; consolidar os dois ramos de aspas | CC ≤ 10 em cada função |
| `scanDelims` (CC 23) | Extrair `_is_left_flanking`/`_is_right_flanking`; retornar `DelimRun` (`NamedTuple`) | CC ≤ 8 |
| `parseCloseBracket` (CC 22) + **D2** | `Bracket` como `dataclass` (resolve a inconsistência `bracketAfter`/`bracket_after` por construção); Extrair `_try_inline_link`, `_try_reference_link`, `_wrap_in_link_node`, `_deactivate_link_openers` | CC ≤ 8; E0606 resolvido |
| `parseReference` (CC 12) | Dividir Fase; ponto único de *rollback* | CC ≤ 6 |
| Seleção de `HTMLunescape` duplicada | Usar `html.unescape` direto (Python 3) | Duplicação jscpd/pylint = 0 |
| Nomes camelCase | **Opcional**, se sobrar tempo: Renomear Função para snake_case, mantendo *aliases* | Reduz `invalid-name` |

Testes unitários novos: D1 (título descartado); regras de *flanking* de `scanDelims` com `*`/`_` entre pontuação, espaço e alfanuméricos; `processEmphasis` com a regra do múltiplo de 3 (`*foo**bar*`); aspas inteligentes com `smart=True` (hoje sem cobertura, `inlines.py:450-460`); links aninhados (desativação de openers).

Exemplos "antes vs. depois" esperados: `parseInline` como tabela de despacho; `dict` de delimitador → `dataclass`; correção de D1 com o teste.

### Etapa 3 — Renderizadores (`render/`)

Motivo: acoplamento por strings com o parser, defeitos D3, D4 e D8, baixa cobertura do RST.

| Alvo | Refatorações / correções |
|---|---|
| `HtmlRenderer.__init__` (**D3**) | `options=None` + cópia defensiva; teste de que o dicionário do chamador não é alterado |
| `Renderer` | Inicializar `buf`/`last_out` em `__init__`; `ReStructuredTextRenderer` chama `super().__init__()` |
| Despacho `getattr`/`hasattr` (**D8**) | Tornar explícito: método `_dispatch` que, para tipo desconhecido, chama um `default_node()` sobrescrevível (no RST, renderiza os filhos ou emite comentário) em vez de descartar em silêncio |
| Padrão `cr`/`tag`/`cr` | Extrair Função `_block_tag(tagname, attrs, entering)` em `paragraph`, `heading`, `block_quote`, `list` |
| `paragraph` (*Message Chain*) | Extrair `_in_tight_list(node)` |
| `reUnsafeProtocol` (**D4**) | Agrupar a alternância: `^(?:javascript|vbscript|file|data):` + teste |

Testes unitários novos: opções `safe`, `sourcepos` e `softbreak`; D3, D4 e D8; renderização RST de `thematic_break` e `html_block`.

### Etapa 4 — Utilitários e CLI (`common.py`, `dump.py`, `main.py`, `cmark.py`, `normalize_reference.py`, `entitytrans.py`)

Motivo: maior redução de tamanho com menor risco; corrige D5, D6, D7 e D9.

| Alvo | Refatorações / correções |
|---|---|
| Código de Python 2 | Remover Código Morto: `entitytrans.py` inteiro, ramos `sys.version_info`, `except UnicodeDecodeError` de `normalize_uri`, *shim* UCS-2 e `_get_smp_regex` em `normalize_reference.py`, `reload(sys)` no `cmark.py`, `from __future__` e `from builtins` |
| `dump.prepare` (**D5**) | Substituir Algoritmo: recursão sobre filhos gerando a árvore aninhada correta. Mudança de comportamento: atualizar o golden master no mesmo PR, com justificativa |
| `dumpAST` (CC 26, **D6**) | Extrair Função com tabela de campos; separar a montagem do texto da impressão (`format_ast()` + `dumpAST()` que imprime) |
| `main.commonmark` (**D7**) | Substituir Condicional por dicionário `formato → função`; corrigir docstring e mensagem de erro |
| `cmark.main` (**D9**) | Respeitar `-o` com `-a`; `sys.exit` em vez de `exit` |

Testes unitários novos: estrutura do JSON (raiz única `document` com filhos aninhados); `dumpAST` com captura de stdout; `commonmark()` para os quatro formatos e formato inválido; CLI com `-o`.

> **Se o tempo apertar**, a ordem de corte é: renomeações camelCase → snake_case (etapa 2), depois etapa 3, depois etapa 4. As etapas 0, 1 e 2 (sem as renomeações) são o núcleo do trabalho. A remoção de Python 2 (etapa 4) é simples e pode ser feita a qualquer momento, inclusive como "aquecimento".

## 4. Fluxo no GitHub

1. **Pré-requisito:** o repositório `LucasPeluso1/Refatoracao-Sheila` (fork de `readthedocs/commonmark.py`) com a tag `v-legado` (ver seção 6). Ao abrir cada PR, confira que a base é `LucasPeluso1/Refatoracao-Sheila:master`, e não o repositório original.
2. **Uma branch e um PR por etapa**, sempre a partir da `master` atualizada:

   | Etapa | Branch | PR |
   |---|---|---|
   | 0 | `refactor/00-rede-de-seguranca` | "Etapa 0: testes de caracterização e CI" |
   | 1 | `refactor/01-parser-blocos` | "Etapa 1: refatoração do parser de blocos" |
   | 2 | `refactor/02-parser-inlines` | "Etapa 2: refatoração do parser de inlines" |
   | 3 | `refactor/03-renderizadores` | "Etapa 3: refatoração dos renderizadores" |
   | 4 | `refactor/04-utilitarios-cli` | "Etapa 4: remoção de Python 2, utilitários e CLI" |

3. **Commits atômicos** com mensagem no formato `refactor(blocos): Extrair Função _match_open_containers` ou `fix(inlines): descarta título fora do fim da linha (D1)`.
4. **Regra de merge:** o CI precisa estar verde (649/649 da spec, golden master, testes unitários). Configure *branch protection* na `master` exigindo o check do workflow.
5. **Corpo do PR:** refatorações aplicadas (nome do catálogo de Fowler), tabela de métricas antes/depois das funções afetadas, defeitos corrigidos com link para o teste e um trecho "antes vs. depois".
6. Ao final, tag `v-refatorado` na `master`.

## 5. Plano de atualização tecnológica (futuro)

Itens fora do escopo obrigatório, para a seção "trabalhos futuros" do relatório. Alguns entram parcialmente nas etapas acima (marcados com ✔).

| Item | Ação | Benefício |
|---|---|---|
| Remover Python 2 ✔ (etapa 4) | Declarar `requires-python = ">=3.10"`; remover `future`, `__future__`, `builtins`, `entitytrans.py` | Cerca de 2.400 linhas a menos; elimina erros E0602 |
| `pyproject.toml` | Migrar `setup.py` + `setup.cfg` para `pyproject.toml` (PEP 621), *backend* setuptools ou hatchling; licença como expressão SPDX | Remove os avisos de depreciação do setuptools observados na instalação |
| Type hints | Anotar `Node`, `Parser`, `InlineParser` e os renderizadores; verificar com `mypy --strict` no CI; distribuir `py.typed` | Documenta contratos (ex.: `BlockContinue`) e pega erros como D1 e D2 estaticamente |
| CI com GitHub Actions ✔ (etapa 0) | Matriz Python 3.10–3.13; jobs de lint (`ruff`), tipos (`mypy`), testes com cobertura e coleta de métricas | Substitui o Travis CI, que o projeto não usa mais |
| Ferramental | `ruff` no lugar de flake8 + isort; `pre-commit`; Dependabot já existe (`.github/dependabot.yml`) | Padronização automática |
| Especificação | Atualizar `spec.txt` para CommonMark 0.31.2 e medir quantos exemplos falham | Quantifica o atraso funcional |
| Comparação com o **markdown-it-py** | Benchmark de desempenho (`timeit` sobre a spec e um documento grande) e de conformidade; comparar arquitetura: o markdown-it-py é port do markdown-it (JS), baseado em *tokens* e regras plugáveis, com type hints e mantido pela Executable Books; o commonmark.py é port do commonmark.js, baseado em AST e sem extensões | Justifica tecnicamente a descontinuação e serve de discussão no relatório. Opcional: uma camada de compatibilidade `commonmark()` → `markdown_it.MarkdownIt("commonmark").render()` como estratégia de migração (padrão *Strangler Fig*) |

## 6. Preparação do repositório e demonstração lado a lado

### 6.1 Repositório

`LucasPeluso1/Refatoracao-Sheila` é um fork de `readthedocs/commonmark.py`. A branch `master` aponta para o commit `df7dcb7` (release 0.9.2), com todo o histórico original (607 commits). O remote `origin` aponta para o fork. Opcionalmente, mantenha o original como `upstream` para referência:

```bash
git remote add upstream https://github.com/readthedocs/commonmark.py.git
```

### 6.2 Tag da versão legada

```bash
git tag -a v-legado df7dcb7 -m "Versão legada original: commonmark.py 0.9.2 (baseline: 649/649 da spec)"
```

```bash
git push origin v-legado
```

### 6.3 Demonstração (etapa 5)

Duas cópias de trabalho e dois ambientes virtuais, sem trocar de branch durante a apresentação:

```bash
git worktree add ../commonmark-legado v-legado
```

Depois, em cada diretório, `python -m venv .venv && .venv/bin/pip install -e .` e execute, em dois terminais lado a lado:

```bash
python commonmark/tests/run_spec_tests.py -np -s
```

```bash
echo '[foo]: /url
"title" ok

[foo]' | cmark
```

O segundo comando mostra o defeito D1 na versão legada e a saída corrigida na refatorada. Complemente com `radon cc -s -n C commonmark` nas duas pastas para mostrar a queda de complexidade.
