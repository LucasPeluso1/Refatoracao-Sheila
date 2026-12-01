# Antes vs. depois — refatoração do núcleo do parser

> Versão legada: tag `v-legado` (commit `df7dcb7`). Métricas brutas em `docs/metricas-antes/` e `docs/metricas-depois/`.
> Rede de segurança: suíte da spec CommonMark 0.29 (649 exemplos) executada depois de **cada** refatoração; 649/649 em todas as etapas.

## Resumo dos resultados

| Indicador | Antes | Depois |
|---|---:|---:|
| Exemplos da spec passando | 649 / 649 | 649 / 649 |
| Testes automatizados (pytest) | 0 | 680 (649 exemplos da spec + 1 de contagem + 30 unitários novos) |
| Complexidade ciclomática média (radon) | 3,79 | 3,54 |
| Funções com CCN > 15 (lizard) | 7 | 5 |
| Parcela do código nessas funções (lizard, "nloc Rt") | 24% | 17% |
| Nota do pylint | 8,36 | 8,42 |
| Pior função do projeto | `incorporate_line`, CC 36 | `processEmphasis`, CC 33 (não refatorada) |
| Defeitos corrigidos | — | D1 (título vazando) e D3 (argumento padrão mutável) |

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
