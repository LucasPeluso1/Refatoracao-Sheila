# Antes vs. depois — refatoração do núcleo do parser

> Versão legada: tag `v-legado` (commit `df7dcb7`). Métricas brutas em `docs/metricas-antes/` e `docs/metricas-depois/`.
> Rede de segurança: suíte da spec CommonMark 0.29 (649 exemplos) executada depois de **cada** refatoração; 649/649 em todas as etapas.

## Resumo dos resultados

O trabalho foi feito em duas rodadas. A primeira (seções 1 a 5) atacou as duas piores funções do parser. A segunda (seções 6 a 12) completou o plano: rede de testes de caracterização, refatoração das funções restantes acima de CC 10, remoção do código de Python 2 e correção de todos os defeitos encontrados.

| Indicador | Legado (`v-legado`) | 1ª rodada | Final |
|---|---:|---:|---:|
| Exemplos da spec passando | 649 / 649 | 649 / 649 | 649 / 649 |
| Testes automatizados (pytest) | 28 (unittest) | 680 | **2.740** |
| Linhas de código-fonte (SLOC, radon) | 4.459 | 4.472 | **1.937** (−57%) |
| Complexidade ciclomática média (radon) | 3,79 | 3,54 | **2,99** |
| Pior complexidade de uma função | 36 (`incorporate_line`) | 33 (`processEmphasis`) | **10** (`_add_line_to_container`) |
| Funções com rank C, D ou E (CC ≥ 11) | 14 | 13 | **0** |
| Funções com CCN > 15 (lizard) | 7 | 5 | **0** |
| MI de `blocks.py` | 6,85 (C) | 5,31 (C) | **9,08 (B)** |
| MI de `inlines.py` | 13,70 (B) | 15,23 (B) | **16,19 (B)** |
| Duplicação (jscpd) | 0,38% | 0,38% | **0%** |
| Nota do pylint | 8,36 | 8,42 | **8,64** |
| Cobertura (linhas + ramos) | 76% (spec) | 76% (spec) | **95%** (suíte completa) |
| Defeitos corrigidos | — | D1, D3 | **D1 a D12** |

---

## 1. Substituir Literal Mágico (*Replace Magic Literal*) — `blocks.py`

**Antes** — o significado dos retornos 0, 1 e 2 só existia num comentário:

```python
class BlockStarts(object):
    """Block start functions.

    Return values:
    0 = no match
    1 = matched container, keep going
    2 = matched leaf, no more block starts
    """
    ...
    @staticmethod
    def thematic_break(parser, container=None):
        if not parser.indented and re.search(...):
            ...
            return 2
        return 0
```

**Depois** — o contrato virou tipo:

```python
class BlockStart(IntEnum):
    """Result of a BlockStarts function: did the line open a new block?"""
    NO_MATCH = 0   # nothing started here
    CONTAINER = 1  # a container block started; keep looking for more
    LEAF = 2       # a leaf block started; stop looking

    @staticmethod
    def thematic_break(parser, container=None):
        if not parser.indented and re.search(...):
            ...
            return BlockStart.LEAF
        return BlockStart.NO_MATCH
```

**Melhoria:** 33 `return` numéricos passaram a ter nome (`BlockContinue` para `continue_`, `BlockStart` para as aberturas de bloco). Quem lê `return BlockContinue.LINE_CONSUMED` entende a intenção sem procurar o comentário (Martin: "nomes que revelam intenção"). Por herdar de `IntEnum`, os valores continuam iguais a 0/1/2, então código externo que comparava com inteiros não quebra.

**Métricas:** sem efeito na complexidade (a mudança é de legibilidade); preparou o terreno para a refatoração 2.

---

## 2. Extrair Método (*Extract Function*) — `Parser.incorporate_line`

**Antes** — 139 linhas, CC 36, três fases misturadas (trecho):

```python
def incorporate_line(self, ln):
    all_matched = True
    container = self.doc
    self.oldtip = self.tip
    self.offset = 0
    ...
    while True:
        last_child = container.last_child
        if not (last_child and last_child.is_open):
            break
        container = last_child
        self.find_next_nonspace()
        rv = self.blocks[container.t].continue_(self, container)
        if rv == 0:
            pass
        elif rv == 1:
            all_matched = False
        elif rv == 2:
            self.last_line_length = len(ln)
            return
        ...
    # (+ 90 linhas: novos blocos, last_line_blank, bloco HTML, parágrafo)
```

**Depois** — o método conta a história em quatro linhas; cada fase tem nome e docstring:

```python
def incorporate_line(self, ln):
    """Analyze a line of text and update the document appropriately."""
    self._start_line(ln)
    container = self._match_open_containers()
    if container is not None:
        container = self._open_new_blocks(container)
        self._add_line_to_container(container)
    self.last_line_length = len(self.current_line)
```

Funções extraídas: `_start_line`, `_match_open_containers` (passo 1 do algoritmo), `_open_new_blocks` (passo 2), `_try_block_starts`, `_add_line_to_container` (passo 3) e, por **Decompor Condicional** (*Decompose Conditional*), `_ignores_blank_line` e `_closes_html_block`.

**Melhoria:** o método segue o algoritmo de três passos descrito no diagnóstico. A variável de controle `all_matched` e o índice manual `i` do laço de aberturas desapareceram. As condicionais de quatro termos ganharam nomes. Cada passo é testável isoladamente (seis testes novos, mais cinco casos parametrizados de `_try_block_starts`).

**Métricas (lizard):**

| Função | NLOC | CCN | Linhas |
|---|---:|---:|---:|
| `incorporate_line` (antes) | 91 | **36** | 139 |
| `incorporate_line` (depois) | 7 | **2** | 12 |
| `_start_line` | 8 | 1 | 10 |
| `_match_open_containers` | 17 | 6 | 23 |
| `_open_new_blocks` | 16 | 6 | 24 |
| `_try_block_starts` | 7 | 3 | 8 |
| `_add_line_to_container` | 22 | 12 | 30 |
| `_ignores_blank_line` | 7 | 6 | 13 |
| `_closes_html_block` | 5 | 3 | 6 |

A maior função resultante tem CCN 12, um terço da original.

**Ponto de atenção:** o índice de manutenibilidade do arquivo `blocks.py` caiu de 6,85 para 5,31. O MI do radon é calculado por arquivo e penaliza o número de linhas e o volume de Halstead. Extrair métodos acrescenta assinaturas, docstrings e linhas, então o MI do arquivo pode cair mesmo com cada função ficando mais simples. Por isso a análise deste trabalho usa a complexidade por função (CC/CCN) como métrica principal e o MI como indicador secundário.

---

## 3. Substituir Condicional por Polimorfismo (tabela de despacho) — `InlineParser.parseInline`

**Antes** — `if/elif` com 11 ramos sobre o caractere atual, CC 17:

```python
def parseInline(self, block):
    res = False
    c = self.peek()
    if c is None:
        return False
    if c == '\n':
        res = self.parseNewline(block)
    elif c == '\\':
        res = self.parseBackslash(block)
    elif c == '`':
        res = self.parseBackticks(block)
    elif c == '*' or c == '_':
        res = self.handleDelim(c, block)
    elif c == "'" or c == '"':
        res = self.options.get('smart') and self.handleDelim(c, block)
    elif c == '[':
        res = self.parseOpenBracket(block)
    # ... mais 5 ramos ...
    else:
        res = self.parseString(block)
    if not res:
        self.pos += 1
        block.append_child(text(c))
    return True
```

**Depois** — uma tabela montada no construtor e um método curto:

```python
# em __init__
self.inline_parsers = {
    '\n': self.parseNewline,
    '\\': self.parseBackslash,
    '`': self.parseBackticks,
    '*': self.parseEmphasisDelim,
    '_': self.parseEmphasisDelim,
    "'": self.parseSmartQuote,
    '"': self.parseSmartQuote,
    '[': self.parseOpenBracket,
    '!': self.parseBang,
    ']': self.parseCloseBracket,
    '<': self.parseAutolinkOrHtmlTag,
    '&': self.parseEntity,
}

def parseInline(self, block):
    c = self.peek()
    if c is None:
        return False
    parse = self.inline_parsers.get(c, self.parseString)
    if not parse(block):
        self.pos += 1
        block.append_child(text(c))
    return True
```

**Melhoria:** adicionar uma nova construção inline passa a ser uma entrada na tabela, sem mexer na lógica de despacho (princípio aberto/fechado). Os três casos que antes eram expressões soltas viraram métodos com nome e docstring (`parseEmphasisDelim`, `parseSmartQuote`, `parseAutolinkOrHtmlTag`).

**Métricas (lizard):** `parseInline` passou de NLOC 31 / **CCN 17** / 40 linhas para NLOC 9 / **CCN 3** / 16 linhas.

---

## 4. Correção do defeito D1 — `InlineParser.parseReference`

Não é refatoração: é **mudança de comportamento**, feita com teste antes e em commit separado.

**Antes** — comparação no lugar de atribuição (`inlines.py:803`):

```python
            else:
                # the potential title we found is not at the line end,
                # but it could still be a legal link reference if we
                # discard the title
                title == ''
```

**Depois:**

```python
                title = ''
```

**Efeito observável:**

```text
Entrada:  [foo]: /url
          "title" ok

          [foo]

Antes:    <p><a href="/url" title="title">foo</a></p>   ← título que deveria ser descartado
Depois:   <p><a href="/url">foo</a></p>
```

A suíte da spec não detectava o defeito porque o exemplo correspondente não usa o link `[foo]` depois de defini-lo. Testes: `test_d1_title_not_at_line_end_is_discarded` (falhava antes da correção) e `test_d1_title_at_line_end_is_kept` (garante que o caso normal não mudou).

---

## 5. Remover argumento padrão mutável — `HtmlRenderer.__init__`, `Parser.__init__`, `InlineParser.__init__` (defeito D3)

**Antes:**

```python
class HtmlRenderer(Renderer):
    def __init__(self, options={}):
        options['softbreak'] = options.get('softbreak') or '\n'
        ...
        self.options = options
```

O mesmo dicionário `{}` era compartilhado por todas as instâncias criadas sem argumento, e o construtor alterava o dicionário recebido do chamador (efeito colateral; Martin: "não tenha efeitos colaterais").

**Depois:**

```python
    def __init__(self, options=None):
        # copy, so the caller's dict is never modified
        options = dict(options) if options else {}
        options['softbreak'] = options.get('softbreak') or '\n'
```

**Melhoria:** some o aviso W0102 do pylint em três construtores. `InlineParser.delimiters` também passou a ser inicializado no construtor (antes era criado fora do `__init__`, aviso W0201 que também sumiu). Testes: `test_d3_html_renderer_does_not_modify_callers_options`, `test_d3_renderers_do_not_share_options` e `test_d3_parsers_do_not_share_options`.

---

# Segunda rodada

## 6. Rede de segurança: testes de caracterização (Feathers)

A suíte da spec só verifica HTML. Antes de mexer nas outras saídas, o comportamento da versão legada foi **congelado**:

- `tests/golden/gerar_golden.py` executa a versão `v-legado` sobre as 650 entradas (649 exemplos + `test.md`) e grava as saídas RST, JSON e AST, inclusive exceções, em `tests/golden/*.json`.
- `tests/test_golden.py` compara a versão atual com esses arquivos (1.950 casos), mais 20 casos do modo *smart* e 22 casos-limite de links e referências, também gerados a partir da versão legada.
- `tests/test_cli.py` caracteriza a linha de comando.

**Resultado:** a primeira rodada de refatoração produzia exatamente as mesmas saídas RST, JSON e AST da legada nas 650 entradas, o que prova que ela preservou também o comportamento não coberto pela spec. O golden master revelou ainda um defeito novo (D10: o RST lançava exceção em 2 entradas).

Quando um defeito dessas saídas foi corrigido de propósito, cada diferença do golden master foi revisada (e verificada automaticamente) antes de regenerar o arquivo.

## 7. Substituir Registro por Classe + Extrair Método — `processEmphasis`, `scanDelims`, `parseCloseBracket`

**Antes** — a pilha de delimitadores era uma lista encadeada de `dict` com chaves livres:

```python
self.delimiters = {
    'cc': cc,
    'numdelims': numdelims,
    'origdelims': numdelims,
    'node': node,
    'previous': self.delimiters,
    'next': None,
    'can_open': res.get('can_open'),
    'can_close': res.get('can_close'),
}
...
odd_match = (closer.get('can_open') or
             opener.get('can_close')) and \
             closer['origdelims'] % 3 != 0 and \
             (opener['origdelims'] +
              closer['origdelims']) % 3 == 0
```

**Depois** — classes com atributos declarados (`Delimiter`, `Bracket`, `DelimRun`) e a regra do múltiplo de 3 com nome:

```python
def is_odd_match(opener, closer):
    """The "rule of 3": a run that can both open and close cannot match
    another run if their combined length is a multiple of 3, unless both
    lengths are multiples of 3 (CommonMark spec, section 6.4)."""
    return bool((closer.can_open or opener.can_close) and
                closer.origdelims % 3 != 0 and
                (opener.origdelims + closer.origdelims) % 3 == 0)
```

`processEmphasis` virou um laço que delega a `_find_opener`, `_emphasize` e `_close_quote`; `scanDelims` delega a `flanking` e `can_open_and_close` (as regras de *left/right-flanking* da spec); `parseCloseBracket` delega a `_try_inline_link`, `_try_reference_link` e `_deactivate_link_openers`.

**Melhoria:** com classes, um erro de digitação no nome de um campo vira `AttributeError` imediato, em vez de um `dict.get` que devolve `None` em silêncio. Foi exatamente assim que o defeito **D2** existia: a chave era gravada como `'bracketAfter'` e lida como `'bracket_after'`. Com a classe `Bracket`, o defeito desapareceu por construção.

| Função | CCN antes | CCN depois | Linhas antes → depois |
|---|---:|---:|---:|
| `processEmphasis` | 33 | 8 | 118 → 40 |
| `scanDelims` | 23 | 4 | 62 → 18 |
| `parseCloseBracket` | 22 | 8 | 109 → 49 |
| `parseLinkDestination` | 14 | 3 | 41 → 12 |
| `parseReference` (Dividir Fase) | 12 | 3 | 69 → 16 |
| `parse_list_marker` | 18 | 6 | 67 → 26 |
| `CodeBlock.continue_` | 11 | 2 | 27 → 3 |
| `dumpAST` → `_ast_lines` (Substituir Algoritmo) | 26 | 9 | 53 → 21 |

**Cuidado preservado:** em `processEmphasis`, a variável `odd_match` mantém o valor do closer anterior quando nenhum opener é examinado (comportamento herdado do commonmark.js). A versão extraída repassa esse valor explicitamente para não mudar o resultado.

## 8. Subir Método (*Pull Up Method*) — subclasses de `Block`

**Antes** — `Heading` e `ThematicBreak` eram idênticas (o único clone do jscpd), e várias subclasses repetiam métodos vazios:

```python
class Heading(Block):
    accepts_lines = False

    @staticmethod
    def continue_(parser=None, container=None):
        # A heading can never container > 1 line, so fail to match:
        return 1

    @staticmethod
    def finalize(parser=None, block=None):
        return

    @staticmethod
    def can_contain(t):
        return False
```

**Depois** — a classe base tem o comportamento padrão e cada subclasse só declara o que difere:

```python
class Heading(Block):
    """A heading never spans more than one line (all defaults)."""
```

O registro `Parser.blocks`, antes montado por reflexão (`Block.__subclasses__()` com conversão de CamelCase por regex), virou um dicionário explícito. **Duplicação: 0,38% → 0%.**

## 9. Remover Código Morto — compatibilidade com Python 2

| Removido | Linhas |
|---|---:|
| `entitytrans.py` (cópia de `html.unescape` do Python 3.4) | 2.353 |
| Tabela de *case folding* e regex UCS-2 de `normalize_reference.py` | ~150 |
| Seleção duplicada de `HTMLunescape` (`common.py` e `inlines.py`) | 20 |
| Contorno de `UnicodeDecodeError` em `normalize_uri` | 13 |
| `from __future__`, `from builtins`, `class X(object)`, `reload(sys)`, `raw_input` | ~25 |

Antes de remover a tabela de *case folding*, foi verificado que `str.casefold()` do Python 3 cobre todos os seus caracteres (`_check_native` retornava `True`). O empacotamento passou a declarar `python_requires='>=3.10'`, perdeu a dependência `future` e o Travis CI (morto) foi removido. **SLOC: 4.459 → 1.937.**

## 10. Correções da segunda rodada (teste primeiro, commit separado)

| ID | Defeito | Correção |
|---|---|---|
| D2 | `bracketAfter` gravado × `bracket_after` lido | Classe `Bracket` (seção 7) |
| D4 | `^javascript:\|vbscript:\|...`: o `^` só ancorava a 1ª alternativa; `http://x/?q=data:` era bloqueado no modo `safe` | `^(?:javascript\|vbscript\|file\|data):` |
| D5 | `dumpJSON` achatava a árvore e repetia o documento | Recursão sobre os filhos; verificado nas 650 entradas que o JSON contém exatamente os nós da AST |
| D6 | `dumpAST` imprimia campos vazios, `Info` duas vezes, nós repetidos e sem hierarquia | Tabela de campos + recursão; `format_ast` devolve texto |
| D7 | Mensagem de erro sem `'rst'`, docstring com exemplo errado, formato `'ast'` retornava `None` | Tabela de renderizadores; doctest passa |
| D8 | RST descartava em silêncio linhas horizontais e HTML | Transição `----` e diretiva `.. raw:: html`, validadas com o docutils (zero avisos) |
| D9 | CLI ignorava `-o` com `-a` | CLI usa `commonmark()` para todos os formatos |
| **D10** (novo) | RST: sublinhado do título media só o 1º nó (RST inválido) e quebrava com título vazio ou começando por link/ênfase | Mede o texto renderizado do título |
| **D11** (novo) | Link inline que não fecha (`[a](/u [b]`) não voltava a posição: o texto `(/u ` era engolido e `a` virava link para o destino de `[b]` | Volta a posição, como o commonmark.js |
| **D12** (novo) | A CLI lia a entrada e escrevia a saída padrão na codificação do console. No Windows (cp1252), `Título` virava `TÃ­tulo`. Encontrado ao rodar os testes no Windows, ambiente que o CI não cobria | Entrada e saída padrão reconfiguradas para UTF-8; job de Windows adicionado ao CI |

**Antes vs. depois do D11:**

```text
Entrada:  [a](/u [b]

          [b]: /bdest

Antes:    <p><a href="/bdest">a</a></p>              ← "(/u " sumiu; link errado
Depois:   <p>[a](/u <a href="/bdest">b</a></p>
```

## 11. Integração contínua

`.github/workflows/testes.yml` executa flake8, os testes do pytest e o runner legado da spec nas versões 3.10 a 3.14 do Python no Linux, e na 3.14 no Windows, a cada push e pull request. O job de Windows foi acrescentado depois que o defeito D12 apareceu só nesse sistema.

## 12. O que ainda pode melhorar

- **Docstrings:** 102 funções e classes ainda sem docstring (pylint `missing-*-docstring`), principalmente métodos curtos do `HtmlRenderer` e de `BlockStarts`.
- **Nomes:** o `InlineParser` mantém os métodos públicos em camelCase (`parseInline`, `processEmphasis`) para não quebrar quem os usa; renomear para snake_case exigiria *aliases* depreciados.
- **`_add_line_to_container`** (CC 10) e **`_skip_bare_destination`** (CC 9) são as funções mais complexas restantes.
- **Especificação:** o projeto segue a spec 0.29; a atual é a 0.31.2.
- **Type hints e `pyproject.toml`** continuam como trabalho futuro.
