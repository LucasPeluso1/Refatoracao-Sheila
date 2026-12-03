# 02 — Engenharia reversa e diagnóstico de débito técnico

> Etapa 2 do trabalho. Commit analisado: `df7dcb7` (commonmark.py 0.9.2), Python 3.13.18.
> Relatórios brutos em [`docs/metricas-antes/`](metricas-antes/). Para reproduzir, use [`docs/coletar-metricas.sh`](coletar-metricas.sh).
> Os números de linha se referem ao commit analisado.

## 1. Arquitetura recuperada

### 1.1 Módulos e responsabilidades

| Módulo | SLOC | Responsabilidade | Classes / funções principais |
|---|---:|---|---|
| `__init__.py` | 6 | Fachada pública do pacote (reexporta a API) | — |
| `main.py` | 20 | API de alto nível `commonmark(text, format)` | `commonmark()` |
| `cmark.py` | 45 | Interface de linha de comando (`cmark`) | `main()` |
| `blocks.py` | 687 | **Fase 1 do parsing**: estrutura de blocos, linha a linha | `Parser`, `BlockStarts`, `Block` e 9 subclasses, `parse_list_marker()` |
| `inlines.py` | 622 | **Fase 2 do parsing**: conteúdo inline de parágrafos e títulos; definições de referência | `InlineParser` (26 métodos públicos), `smart_dashes()` |
| `node.py` | 146 | Modelo da AST e percurso | `Node`, `NodeWalker`, `is_container()` |
| `render/renderer.py` | 21 | Classe base dos renderizadores (despacho por tipo de nó) | `Renderer` |
| `render/html.py` | 179 | Renderização HTML | `HtmlRenderer` |
| `render/rst.py` | 109 | Renderização reStructuredText | `ReStructuredTextRenderer` |
| `dump.py` | 87 | Exportação da AST (JSON e texto de depuração) | `prepare()`, `dumpJSON()`, `dumpAST()` |
| `common.py` | 91 | Regex compartilhadas, escape/unescape, normalização de URI | `unescape_string()`, `normalize_uri()`, `escape_xml()` |
| `normalize_reference.py` | 119 | Normalização de rótulos de link (*case folding* Unicode) | `normalize_reference()` |
| `entitytrans.py` | 2.327 | Tabela de entidades HTML5 e `_unescape` (cópia do Python 3.4, só usada em Python < 3.4) | `_unescape()` |

### 1.2 Dependências entre módulos

```mermaid
graph TD
    CLI["cmark.py<br/>(CLI)"] --> PKG["__init__.py<br/>(fachada)"]
    PKG --> MAIN["main.py<br/>commonmark()"]
    PKG --> BLOCKS
    PKG --> DUMP
    PKG --> HTML
    PKG --> RST
    MAIN --> BLOCKS["blocks.py<br/>Parser / BlockStarts / Block*"]
    MAIN --> DUMP["dump.py<br/>dumpJSON / dumpAST"]
    MAIN --> HTML["render/html.py<br/>HtmlRenderer"]
    MAIN --> RST["render/rst.py<br/>ReStructuredTextRenderer"]
    BLOCKS --> INLINES["inlines.py<br/>InlineParser"]
    BLOCKS --> NODE["node.py<br/>Node / NodeWalker"]
    BLOCKS --> COMMON["common.py"]
    INLINES --> NODE
    INLINES --> COMMON
    INLINES --> NORM["normalize_reference.py"]
    INLINES -. "Python < 3.4" .-> ENT["entitytrans.py"]
    COMMON -. "Python < 3.4" .-> ENT
    DUMP --> NODE
    HTML --> RENDERER["render/renderer.py<br/>Renderer"]
    HTML --> COMMON
    RST --> RENDERER
    RENDERER -. "duck typing: node.t, walker()" .-> NODE
```

Observações:

- O grafo não tem ciclos, mas `blocks.py` e `inlines.py` têm **acoplamento bidirecional em tempo de execução**: o `Parser` de blocos chama `InlineParser.parseReference()` durante a finalização de parágrafos (`blocks.py:403`, `blocks.py:523`). Ou seja, a fase 1 depende de um método da fase 2.
- Os renderizadores não importam `node.py`, mas dependem dele por convenção: o nome de cada método do renderizador precisa ser igual à string `node.t` produzida pelo parser (`renderer.py:17-19`).
- As setas tracejadas para `entitytrans.py` são caminhos que nunca executam em Python ≥ 3.4 (cobertura de 0%).

### 1.3 Fluxo de dados: de Markdown a HTML

```mermaid
flowchart LR
    IN[/"texto Markdown (str)"/] --> SPLIT["Parser.parse()<br/>re.split em linhas<br/>blocks.py:881"]
    SPLIT --> LOOP{"para cada linha"}
    LOOP --> INC["incorporate_line()<br/>blocks.py:711"]
    INC --> CONT["1. continue_() de cada bloco aberto<br/>(retorno 0/1/2)"]
    CONT --> STARTS["2. BlockStarts.*<br/>tenta abrir novos blocos"]
    STARTS --> ADD["3. add_line() no bloco folha<br/>ou parágrafo novo / continuação preguiçosa"]
    ADD --> LOOP
    LOOP -- "fim da entrada" --> FIN["finalize() em todos os blocos<br/>Paragraph.finalize → parseReference → refmap"]
    FIN --> PI["process_inlines()<br/>NodeWalker sobre a árvore de blocos"]
    PI --> INL["InlineParser.parse()<br/>em paragraph/heading<br/>parseInline + processEmphasis"]
    INL --> AST[("AST: Node<br/>(lista duplamente encadeada)")]
    AST --> R["HtmlRenderer.render()<br/>NodeWalker: eventos entering/exiting"]
    R --> DISP["getattr(self, node.t)<br/>paragraph(), emph(), link()..."]
    DISP --> OUT[/"HTML (str)"/]
    AST -.-> RSTR["ReStructuredTextRenderer"] -.-> RSTOUT[/"RST"/]
    AST -.-> DJ["dumpJSON / dumpAST"] -.-> JOUT[/"JSON / texto"/]
```

Resumo do algoritmo (o mesmo do commonmark.js):

1. **Blocos.** Cada linha é processada em três passos: (a) para cada bloco aberto, do documento até a folha, `continue_` decide se a linha continua aquele bloco; (b) as funções de `BlockStarts` tentam abrir novos contêineres, na ordem fixa de `BlockStarts.METHODS`; (c) o texto restante vai para o bloco folha. Blocos não casados são fechados com `finalize`.
2. **Referências.** Ao finalizar um parágrafo, as linhas iniciais no formato `[rótulo]: destino "título"` viram entradas no `refmap` e saem do texto.
3. **Inlines.** Com a árvore de blocos pronta, `process_inlines` percorre parágrafos e títulos e o `InlineParser` converte `string_content` em nós inline. Ênfase e links são resolvidos por pilhas de delimitadores e colchetes (`processEmphasis`, `parseCloseBracket`).
4. **Renderização.** O `NodeWalker` emite pares (nó, entrando?) e o `Renderer` chama o método com o nome do tipo do nó.

## 2. Métricas de débito técnico

Ferramentas: radon 6.0.1, lizard 1.26.1, pylint 4.1.5, flake8 7.5.0, jscpd 4.0.5 e coverage 7.18.0. Os testes ficam fora de todas as medições (`commonmark/tests/*`).

### 2.1 Visão geral

| Indicador | Valor | Fonte |
|---|---:|---|
| Exemplos da spec CommonMark 0.29 | **649 passam / 0 falham** | `spec-tests.txt` |
| Testes unitários / RST | 15 OK / 13 OK | `unit-tests.txt`, `rst-tests.txt` |
| Funções, métodos e classes analisados (radon) | 187 | `radon-cc.txt` |
| Complexidade ciclomática média (radon) | 3,79 (A) | `radon-cc.txt` |
| Blocos com CC ≥ 11 (ranks C, D, E) | 14 (9 C, 3 D, 2 E) | `radon-cc.json` |
| Funções acima do limite padrão do lizard (CCN > 15) | 7, que somam **24% do NLOC** | `lizard.txt` |
| Duplicação textual (jscpd, ≥ 5 linhas) | 1 clone, 11 linhas (0,38%) | `jscpd.txt` |
| Duplicação (pylint `duplicate-code`, ≥ 4 linhas) | 1 ocorrência | `pylint-duplicate-code.txt` |
| Nota do pylint (todas as regras) | **8,36 / 10**; 269 mensagens (152 C, 62 R, 50 W, 5 E) | `pylint-full.txt` |
| flake8 | 0 violações | `flake8.txt` |
| Docstrings | 50 de 187 funções/classes (27%) | `ast` (Python) |
| Cobertura de linhas + ramos, **só a suíte da spec** | **76%** | `coverage-spec.txt` |
| Cobertura de linhas + ramos, todas as suítes | 84% | `coverage-todas-suites.txt` |

O flake8 zerado mostra que o projeto cuidava do **estilo**. A nota do pylint e as métricas de complexidade mostram que o débito está no **design**: métodos longos, objetos anêmicos e nomes herdados do JavaScript.

### 2.2 Métricas por arquivo

MI = índice de manutenibilidade do radon (0–100; A ≥ 20, B 10–19, C < 10). CCN médio = média do lizard por função.

| Arquivo | NLOC | Funções | CCN médio | CC máx. | MI | Rank MI | Cobertura (spec) |
|---|---:|---:|---:|---:|---:|:---:|---:|
| `blocks.py` | 687 | 55 | 3,7 | 36 | **6,85** | **C** | 98% |
| `inlines.py` | 622 | 29 | 6,3 | 33 | **13,70** | **B** | 90% |
| `render/html.py` | 179 | 25 | 2,8 | 7 | 30,93 | A | 85% |
| `node.py` | 146 | 17 | 2,2 | 7 | 37,28 | A | 74% |
| `dump.py` | 87 | 3 | **13,0** | 26 | 43,92 | A | **6%** |
| `common.py` | 91 | 5 | 2,0 | 3 | 49,30 | A | 70% |
| `render/rst.py` | 109 | 19 | 1,8 | 5 | 53,40 | A | **18%** |
| `entitytrans.py` | 2.321 | 2 | 6,5 | 12 | 55,05 | A | **0%** |
| `normalize_reference.py` | 117 | 8 | 4,2 | 13 | 55,58 | A | 45% |
| `cmark.py` | 45 | 1 | 6,0 | 6 | 71,19 | A | **0%** |
| `main.py` | 20 | 1 | 6,0 | 6 | 87,29 | A | 20% |
| `render/renderer.py` | 21 | 4 | 1,8 | 3 | 87,58 | A | 96% |

Os dois núcleos do parser concentram o débito: `blocks.py` é o único arquivo com rank C de manutenibilidade, e `inlines.py` tem o maior CCN médio entre os módulos de parsing. Os módulos periféricos (`dump`, `rst`, `cmark`, `main`) têm a menor cobertura. Isso importa porque a suíte da spec só verifica a saída HTML.

### 2.3 Funções mais complexas (radon cc + lizard)

| # | Função | Arquivo:linhas | CC | NLOC | Tamanho (linhas) | Cobertura |
|---|---|---|---:|---:|---:|---|
| 1 | `Parser.incorporate_line` | `blocks.py:711-849` | **36 (E)** | 91 | 139 | 98% |
| 2 | `InlineParser.processEmphasis` | `inlines.py:359-476` | **33 (E)** | 84 | 118 | ramo de aspas sem teste (450-460) |
| 3 | `dumpAST` | `dump.py:56-108` | 26 (D) | 52 | 53 | 0% |
| 4 | `InlineParser.scanDelims` | `inlines.py:248-308` | 23 (D) | 48 | 62 | parcial |
| 5 | `InlineParser.parseCloseBracket` | `inlines.py:581-689` | 22 (D) | 68 | 109 | parcial |
| 6 | `parse_list_marker` | `blocks.py:85-151` | 18 (C) | 58 | 67 | 100% |
| 7 | `InlineParser.parseInline` | `inlines.py:826-865` | 17 (C) | 31 | 40 | 100% |
| 8 | `InlineParser.parseLinkDestination` | `inlines.py:490-530` | 14 (C) | 35 | 41 | parcial |
| 9 | `_parse_table` | `normalize_reference.py:32-60` | 13 (C) | 28 | 29 | 100% |
| 10 | `InlineParser.parseReference` | `inlines.py:756-824` | 12 (C) | 48 | 69 | parcial |
| 11 | `_get_smp_regex` | `normalize_reference.py:126-149` | 12 (C) | 24 | 24 | 0% (só Python 2) |
| 12 | `_replace_charref` | `entitytrans.py:2308-2335` | 12 (C) | 25 | 28 | 0% (só Python < 3.4) |
| 13 | `prepare` | `dump.py:8-47` | 12 (C) | 28 | 40 | 0% |
| 14 | `CodeBlock.continue_` | `blocks.py:319-345` | 11 (C) | 24 | 27 | 100% |

## 3. Defeitos encontrados durante a engenharia reversa

A leitura do código e o pylint revelaram nove defeitos reais (D1 a D9; D10 a D12 surgiram depois, durante a refatoração) que **a suíte da spec não detecta**. Todos foram reproduzidos no commit analisado. Na refatoração, cada um deve ganhar primeiro um teste que falha e depois a correção, em commit separado da refatoração.

| ID | Local | Defeito | Reprodução / evidência |
|---|---|---|---|
| D1 | `inlines.py:803` (`parseReference`) | `title == ''` é uma comparação sem efeito, quando deveria ser a atribuição `title = ''`. O título que deveria ser descartado vaza para o link | `commonmark('[foo]: /url\n"title" ok\n\n[foo]\n')` gera `<a href="/url" title="title">`; o esperado é `<a href="/url">`. O pylint aponta W0104 |
| D2 | `inlines.py:693` × `inlines.py:636` | A chave é gravada como `'bracketAfter'` (camelCase, vinda do JS) e lida como `'bracket_after'`. A otimização nunca é ativada. Se o nome for corrigido sem cuidado, `reflabel` pode ser usada sem atribuição (pylint E0606 na linha 646) | Inspeção de código + pylint |
| D3 | `render/html.py:22-24` | Argumento padrão mutável `options={}`, e o construtor **altera** o dicionário recebido (`options['softbreak'] = ...`). Efeito colateral no chamador e estado compartilhado entre instâncias | `opts = {}; HtmlRenderer(opts)` deixa `opts == {'softbreak': '\n'}` |
| D4 | `render/html.py:10-11` | Na regex `^javascript:|vbscript:|file:|data:`, a âncora `^` só vale para a primeira alternativa. URLs seguras com `data:` ou `file:` no meio são tratadas como perigosas no modo `safe` (falso positivo herdado do commonmark.js) | `potentially_unsafe("http://ex.com/?q=data:x")` retorna verdadeiro |
| D5 | `dump.py:8-47` (`prepare`) | `dumpJSON` **achata a árvore**: nós de saída (`entering=False`) viram novas entradas na raiz e o documento aparece duas vezes | `commonmark('> *a*\n', 'json')` gera, na raiz, `['document', 'emph', 'paragraph', 'block_quote', 'document']` |
| D6 | `dump.py:102`, `dump.py:63/76` | `if obj.walker:` testa um método e por isso é sempre verdadeiro. "Info" é impresso duas vezes. O parâmetro `topnode` de `prepare` não é usado | Inspeção de código |
| D7 | `main.py:25-26`, `main.py:31` | O exemplo da docstring está errado (`<em>hello</em>` em vez de `<em>hello!</em>`) e a mensagem de erro omite o formato `rst`, que é aceito | `commonmark('x', 'pdf')` gera `format must be 'html', 'json' or 'ast'` |
| D8 | `render/rst.py` + `renderer.py:18` | O renderizador RST não trata `thematic_break`, `html_block`, `html_inline` e `custom_*`. Como o despacho usa `hasattr`, esses conteúdos **somem em silêncio** | `commonmark('a\n\n---\n\n<div>x</div>\n', 'rst')` gera `'\na\n'` |
| D9 | `cmark.py:12-14`, `cmark.py:44-45` | Ramo de Python 2 com `reload` indefinido (pylint E0602). Com `-a`, a AST vai para o stdout e a opção `-o` é ignorada | pylint + inspeção |
| D10 | `render/rst.py:153` (`heading`) | O sublinhado do título é medido pelo `literal` do primeiro filho: sai curto demais (RST inválido) quando o título tem ênfase ou link, e lança exceção quando o título é vazio ou começa com link/ênfase. **Encontrado depois do diagnóstico, pelo golden master da etapa de refatoração** | `commonmark('# foo *bar*\n', 'rst')` gera sublinhado de 4 caracteres para um título de 9; `commonmark('#\n', 'rst')` lança `AttributeError` (exemplos 49 e 183 da spec) |
| D11 | `inlines.py:615-628` (`parseCloseBracket`) | Quando um link inline começa mas não fecha, a posição só é restaurada se o destino for inválido. O rótulo de referência é então lido no lugar errado: o texto é engolido e o link aponta para outro destino. O commonmark.js restaura a posição em qualquer falha. **Encontrado depois do diagnóstico, ao comparar com o commonmark.js durante a refatoração** | `commonmark('[a](/u [b]\n\n[b]: /bdest\n')` gera `<a href="/bdest">a</a>`; o esperado é `[a](/u <a href="/bdest">b</a>` |
| D12 | `cmark.py` (`main`) | A entrada e a saída padrão usam a codificação do console, não UTF-8. No Windows (cp1252), acentos são corrompidos ao ler da entrada padrão ou gravar com `-o`. **Encontrado ao rodar a suíte no Windows, depois da refatoração** | `echo # Título \| cmark` no Windows gera `<h1>TÃ­tulo</h1>` |

> **Situação após a refatoração:** D1 a D12 foram todos corrigidos, cada um com testes escritos antes da correção e em commit separado das refatorações. Detalhes em [`antes-depois/refatoracao.md`](antes-depois/refatoracao.md), seções 4, 5 e 10.

Defeitos menores: `title` repetido na alternância de `reHtmlBlockOpen` (`blocks.py:23-24`), `^^` redundante em `reWhitespaceChar` (`inlines.py:75`) e erros de digitação em comentários (`blocks.py:521` "definitiosn", `inlines.py:574` "openeer").

## 4. Code smells (Fowler e Martin)

Nomenclatura de Fowler (*Refatoração*, 2ª ed.) entre parênteses; princípios de Martin (*Código Limpo*) indicados como "CL".

### 4.1 Método longo (*Long Function*) — CL: "funções devem ser pequenas" e "fazer uma coisa só"

- `blocks.py:711-849` `Parser.incorporate_line`: 139 linhas e três responsabilidades em sequência (casar contêineres abertos, tentar novos blocos, adicionar texto), além de propagar `last_line_blank` e fechar blocos HTML.
- `inlines.py:359-476` `processEmphasis`: 118 linhas. Busca o opener, constrói o nó `emph`/`strong`, trata aspas simples e duplas e atualiza `openers_bottom`, tudo no mesmo laço.
- `inlines.py:581-689` `parseCloseBracket`: 109 linhas. Link inline, link por referência, montagem do nó e desativação de openers anteriores.
- `inlines.py:756-824` `parseReference` (69), `blocks.py:85-151` `parse_list_marker` (67), `inlines.py:248-308` `scanDelims` (62), `dump.py:56-108` `dumpAST` (53).

### 4.2 Condicionais complexas (*Complex Conditional*) — CL: "encapsule condicionais"

- `inlines.py:284-302` (`scanDelims`): regras de *left/right flanking* em expressões booleanas de quatro termos, com ramos especiais para `_` e aspas.
- `inlines.py:386-390` (`processEmphasis`): cálculo de `odd_match` com aritmética módulo 3 numa única expressão.
- `blocks.py:820-825` (`incorporate_line`): `last_line_blank` combina quatro condições aninhadas.
- `blocks.py:836-841`: condição de fechamento de bloco HTML com quatro termos.
- `blocks.py:322-326` (`CodeBlock.continue_`): verificação de cerca de fechamento em quatro termos.

### 4.3 Switch repetido (*Repeated Switches*)

- `inlines.py:838-859` `parseInline`: cadeia de 11 `if/elif` sobre o caractere atual. Seria naturalmente uma tabela de despacho.
- `inlines.py:399-460` `processEmphasis`: `if closercc in '*_' / elif "'" / elif '"'` com ramos quase idênticos para os dois tipos de aspas.
- `main.py:30-41` `commonmark`: quatro `if format == ...` em sequência.
- `blocks.py:744-757` e `784-793`: `if rv == 0 / 1 / 2` com códigos numéricos.

### 4.4 Obsessão por primitivos (*Primitive Obsession*) e números mágicos

- Códigos de retorno **0/1/2** em `continue_` e `BlockStarts` (documentados só em `blocks.py:418-424`), consumidos em `blocks.py:745-757` e `785-793`. Um `Enum` deixaria a intenção explícita.
- Estruturas de dados como `dict` com chaves livres: delimitadores (`inlines.py:330-339`), colchetes (`inlines.py:695-702`), retorno de `scanDelims` (`inlines.py:305-309`) e `list_data` (`blocks.py:89-97`). É essa escolha que permite o defeito D2.
- Tipo de nó como string solta (`node.t == 'paragraph'`) em todo o código; `sourcepos` como listas aninhadas `[[l, c], [l, c]]`.
- Literais `4` (tabulação) repetidos em `blocks.py:618, 660, 688`, embora exista `CODE_INDENT`.

### 4.5 Nomes misteriosos (*Mysterious Name*) — CL: "use nomes que revelem a intenção"

- Abreviações herdadas do JS: `t`, `nxt`, `prv` (`node.py:73-79`), `cc`/`closercc`, `rv` (`blocks.py:744`), `ln`, `m2` (`blocks.py:101`), `res`, `tmp`, `c`, `s`.
- Convenções misturadas: o `InlineParser` tem 26 métodos públicos em camelCase (`parseBackticks`, `scanDelims`...), enquanto `Parser` usa snake_case; `dumpAST`, `dumpJSON` e `HTMLunescape` contrariam a PEP 8 (35 avisos `invalid-name` do pylint).
- `HtmlRenderer.list` (`html.py:162`) sobrescreve o nome de um *builtin*.
- `spnl()` (`inlines.py:148`) sempre retorna `True`, mas é usada como condição em `inlines.py:620` e `624`, o que engana o leitor.

### 4.6 Classe grande (*Large Class*) e classe de dados (*Data Class*)

- `InlineParser` (`inlines.py:113-880`, 768 linhas, 26 métodos públicos, R0904) mistura varredura de texto, pilha de delimitadores, pilha de colchetes, resolução de links e **parsing de definições de referência**, que é usado pelo parser de blocos.
- `Parser` (`blocks.py:588-902`, 20 atributos de instância, R0902) guarda ao mesmo tempo o cursor da linha (`offset`, `column`, `next_nonspace`, `indent`, `partially_consumed_tab`) e o estado da árvore (`tip`, `oldtip`, `doc`, `refmap`).
- `Node` (`node.py:71-95`, 23 atributos) é uma classe de dados que reúne os campos de **todos** os tipos de nó (`fence_char`, `list_data`, `level`, `destination`, `on_enter`...) e também estado interno do parser (`is_open`, `last_line_blank`, `last_line_checked`, `string_content`).

### 4.7 Acoplamento: inveja de recursos, intimidade e cadeias de mensagens

- **Inveja de recursos (*Feature Envy*) / intimidade inapropriada (*Insider Trading*)**: os métodos estáticos das subclasses de `Block` e de `BlockStarts` manipulam diretamente o estado do `Parser` (`parser.offset`, `parser.column`, `parser.tip`). Exemplos: `parse_list_marker` redefine `parser.column` e `parser.offset` (`blocks.py:144-145`) e `setext_heading` troca `parser.tip` (`blocks.py:534`).
- **Parser de blocos acoplado ao de inlines**: `Paragraph.finalize` (`blocks.py:402-408`) e `BlockStarts.setext_heading` (`blocks.py:522-527`) chamam `parser.inline_parser.parseReference`, que reinicia `subject`/`pos` do `InlineParser` como efeito colateral.
- **Parser acoplado ao renderizador por convenção de strings**: `Renderer.render` (`renderer.py:17-19`) despacha com `getattr(self, node.t)` e ignora em silêncio os tipos sem método. O resultado é o defeito D8. Renomear um tipo de nó no parser quebra os renderizadores sem nenhum erro.
- **Cadeia de mensagens (*Message Chains*)**: `HtmlRenderer.paragraph` lê `node.parent.parent.list_data['tight']` (`html.py:102-105`), ou seja, o renderizador precisa conhecer a estrutura interna das listas criada pelo parser.
- **Estado do parser vaza para a saída**: `dump.prepare` exporta `string_content`, um campo interno do parser (`dump.py:22-23`).

### 4.8 Código duplicado (*Duplicated Code*)

A duplicação textual é baixa (0,38%), mas há duplicação **semântica**:

- Seleção de `HTMLunescape` repetida em `common.py:11-20` e `inlines.py:10-19` (detectada pelo jscpd e pelo pylint).
- Laço de extração de definições de referência em `Paragraph.finalize` (`blocks.py:402-408`) e em `BlockStarts.setext_heading` (`blocks.py:522-527`).
- Continuação de citação em `BlockQuote.continue_` (`blocks.py:233-241`) e abertura em `BlockStarts.block_quote` (`blocks.py:438-447`).
- `Heading` e `ThematicBreak` (`blocks.py:281-312`) são idênticas; `Document`, `List`, `BlockQuote` e `Item` repetem os *stubs* `finalize` e `can_contain` da base.
- Os dois ramos de `parseAutolink` (`inlines.py:214-233`) diferem apenas no prefixo `mailto:`.
- "Avançar até o fim da linha", `parser.advance_offset(len(parser.current_line) - parser.offset, False)`, aparece em `blocks.py:469`, `535` e `549`.
- Padrão `cr()`/`tag()`/`cr()` repetido em `paragraph`, `heading`, `block_quote` e `list` do `HtmlRenderer` (`html.py:101-176`).

### 4.9 Código morto (*Dead Code*) e generalidade especulativa

- `entitytrans.py` inteiro (2.353 linhas, 0% de cobertura em Python 3).
- Ramos de Python 2 em `common.py:15-20, 71-89`, `inlines.py:14-19`, `normalize_reference.py:20-29, 118-165`, `cmark.py:12-14` e `entitytrans.py:2322-2325`.
- Parâmetros não usados: 35 avisos `unused-argument`, como `topnode` em `dump.prepare` e `parser=None, container=None` em todos os *stubs* de `Block`.

### 4.10 Comentários e documentação — CL: "comentários não compensam código ruim"

- Só 27% das funções e classes têm docstring (105 avisos `missing-*-docstring`).
- Comentários que mentem: `dumpJSON` diz ser "destructive of block" (`dump.py:51`), o que não é verdade; o exemplo em `main.py:25-26` está errado.
- O contrato de retorno 0/1/2 está num comentário (`blocks.py:418-424`) em vez de estar no tipo.

### 4.11 Efeitos colaterais e acoplamento temporal — CL: "não tenha efeitos colaterais"

- Argumentos padrão mutáveis: `Parser.__init__(options={})` (`blocks.py:589`), `InlineParser.__init__(options={})` (`inlines.py:121`) e `HtmlRenderer.__init__(options={})` (`html.py:22`). Este último ainda altera o dicionário (D3).
- Atributos criados fora do construtor: `InlineParser.delimiters` (`inlines.py:330, 349, 874`) e `Renderer.buf`/`last_out` (`renderer.py:12-13`). `lit()` falha se for chamado antes de `render()`.
- `ReStructuredTextRenderer.__init__` (`rst.py:24`) não chama `super().__init__()`.
- `Parser.blocks` é injetado depois da definição da classe, por reflexão sobre `Block.__subclasses__()` (`blocks.py:905-908`). Criar uma subclasse de `Block` em outro módulo altera o parser.

### 4.12 Argumento sinalizador (*Flag Argument*) — CL: "evite argumentos booleanos"

- `Parser.advance_offset(count, columns)` (`blocks.py:680`) muda de comportamento conforme o booleano `columns`, e as chamadas usam `True`/`False` literais (por exemplo `blocks.py:127, 236, 458`).
- `HtmlRenderer.tag(name, attrs, selfclosing)` (`html.py:35`).

## 5. As 10 funções mais problemáticas e as refatorações recomendadas

Critério de ordenação: complexidade (CC/NLOC) × relevância para o núcleo × presença de defeitos ou smells graves. `_get_smp_regex`, `_replace_charref` e `_parse_table` ficaram fora da tabela porque são código morto ou tabelas de dados. A ação para elas é **Remover Código Morto** (ver plano, etapa 4).

| # | Função (arquivo:linha) | Problemas | Refatorações do catálogo de Fowler |
|---|---|---|---|
| 1 | `Parser.incorporate_line` (`blocks.py:711`) | CC 36, 139 linhas, três fases num método só, códigos mágicos 0/1/2, condicional de quatro termos | **Extrair Função** (*Extract Function*) para `_match_open_containers`, `_open_new_blocks` e `_add_text_to_container`; **Substituir Literal Mágico** (*Replace Magic Literal*) por `Enum` (`BlockContinue.MATCHED/NOT_MATCHED/LINE_CONSUMED`); **Decompor Condicional** (*Decompose Conditional*) para `last_line_blank` |
| 2 | `InlineParser.processEmphasis` (`inlines.py:359`) | CC 33, 118 linhas, 16 variáveis locais, ramos duplicados para aspas | **Extrair Função** (`_find_opener`, `_build_emphasis_node`, `_close_quote`); **Substituir Registro por Classe** (*Replace Record with Data Class*) para `Delimiter`; **Consolidar Expressão Condicional** nos ramos de aspas |
| 3 | `InlineParser.parseCloseBracket` (`inlines.py:581`) | CC 22, 109 linhas, defeito D2, variável possivelmente não atribuída | **Extrair Função** (`_try_inline_link`, `_try_reference_link`, `_wrap_in_link_node`, `_deactivate_link_openers`); **Substituir Condicional Aninhada por Cláusulas de Guarda** (*Replace Nested Conditional with Guard Clauses*); **Renomear Campo** para corrigir `bracket_after` |
| 4 | `InlineParser.scanDelims` (`inlines.py:248`) | CC 23, regras de flanking em expressões longas, retorna `dict` | **Decompor Condicional** + **Extrair Função** (`_is_left_flanking`, `_is_right_flanking`, `_char_class`); **Substituir Registro por Classe** (`DelimRun` como `NamedTuple`/`dataclass`) |
| 5 | `Parser.parse_list_marker` (`blocks.py:85`) | CC 18, 67 linhas, altera o estado do parser (inveja de recursos), retorna `dict` | **Extrair Função** (`_match_list_marker`, `_compute_padding`); **Mover Função** (*Move Function*) para `Parser`; **Substituir Primitivo por Objeto** (`ListData`) |
| 6 | `InlineParser.parseInline` (`inlines.py:826`) | CC 17, `if/elif` com 11 ramos sobre o caractere | **Substituir Condicional por Polimorfismo** na forma de tabela de despacho (`dict` caractere → *handler*), reduzindo a CC para cerca de 3 |
| 7 | `InlineParser.parseReference` (`inlines.py:756`) | CC 12, 69 linhas, defeito D1, seis retornos `self.pos = startpos; return 0` repetidos | Corrigir D1 com teste primeiro; **Dividir Fase** (*Split Phase*: rótulo → destino → título → fim de linha); **Extrair Função** com um único ponto de *rollback* |
| 8 | `dumpAST` (`dump.py:56`) e `prepare` (`dump.py:8`) | CC 26 e 12, cobertura de 0–6%, defeitos D5 e D6, 18 `print` repetidos | **Substituir Algoritmo** (*Substitute Algorithm*: recursão sobre filhos em vez do walker); **Extrair Função** com tabela de campos; **Separar Consulta de Modificador** (montar texto em vez de imprimir) |
| 9 | `InlineParser.parseLinkDestination` (`inlines.py:490`) | CC 14, parser manual marcado com `TODO`, aninhamento de três níveis | **Extrair Função** (`_parse_bare_destination`); **Substituir Condicional Aninhada por Cláusulas de Guarda** |
| 10 | `CodeBlock.continue_` (`blocks.py:319`) | CC 11, dois algoritmos (cercado × indentado) num método, retorno mágico | **Extrair Função** (`_continue_fenced`, `_continue_indented`); **Decompor Condicional** (`_is_closing_fence`); retornar o `Enum` do item 1 |

Refatorações transversais que acompanham a tabela:

- `HtmlRenderer.__init__` (`html.py:22`): **Remover Argumento Padrão Mutável** (`options=None` + cópia), corrigindo D3.
- `Parser.blocks` (`blocks.py:905`): **Substituir Reflexão por Registro Explícito** (dicionário literal de tipo → classe).
- `common.py` / `inlines.py`: **Remover Código Morto** (Python 2) e eliminar a duplicação de `HTMLunescape`.
- Nomes: **Renomear Função** e **Renomear Variável** de forma gradual, mantendo *aliases* depreciados na API pública (`dumpAST`, `Node.t`) para não quebrar usuários.

## 6. Síntese do diagnóstico

1. **O débito está concentrado.** Duas funções têm CC acima de 30 e quatro outras acima de 17. Elas ficam em dois arquivos (`blocks.py` com MI 6,85 e `inlines.py` com MI 13,70) e somam cerca de 24% do código. Refatorar esse núcleo é o que mais move as métricas.
2. **A rede de segurança é forte no núcleo e fraca na periferia.** A suíte da spec cobre 98% de `blocks.py` e 90% de `inlines.py`, mas 0–20% da CLI, do `dump` e do `main` e 18% do RST. Antes de mexer na periferia é preciso escrever testes de caracterização.
3. **Há defeitos reais escondidos pelo débito.** D1 a D9 passaram despercebidos porque a spec só verifica HTML e porque o código usa `dict` com chaves livres, compara em vez de atribuir e despacha por `hasattr`.
4. **O legado de Python 2 pesa no tamanho.** Cerca de 2.400 linhas (mais da metade do SLOC do pacote) são código morto em Python 3. Removê-las é a refatoração de menor risco e maior efeito no tamanho do código.
