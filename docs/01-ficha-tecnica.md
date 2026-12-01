# 01 — Ficha técnica e justificativa da escolha

> Etapa 1 do trabalho de evolução e modernização de sistema legado.
> Commit analisado: `df7dcb7` (release 0.9.2, 28/05/2026), branch `master` de `readthedocs/commonmark.py`.

## 1. Identificação

| Item | Valor |
|---|---|
| Nome | **commonmark.py** (pacote PyPI `commonmark`) |
| Repositório original | https://github.com/readthedocs/commonmark.py |
| Versão analisada | 0.9.2 (release de depreciação) |
| Licença | BSD-3-Clause |
| Situação | **Descontinuado** — README marcado como *No Maintenance Intended*; o próprio projeto recomenda migrar para o `markdown-it-py` (issue #308) |
| Autores originais | Bibek Kafle e Roland Shoemaker (2014); mantido depois por Nikolas Nyby e pela equipe do Read the Docs |
| Histórico | 607 commits, de 13/09/2014 a 28/05/2026; apenas 11 commits desde 2021, quase todos de atualização de dependências e metadados |
| Especificação implementada | CommonMark **0.29** (06/04/2019). A spec atual é a 0.31.2, ou seja, o projeto está duas versões atrás |
| Tamanho | 5.240 linhas físicas (LOC) e 4.459 linhas de código-fonte (SLOC) no pacote, sem contar os testes; 187 funções/classes/métodos |

## 2. Objetivo do sistema

O commonmark.py é um *parser* e renderizador de Markdown escrito em Python puro, sem dependências nativas. Ele segue a especificação CommonMark, que define sem ambiguidade como cada construção Markdown deve ser interpretada. O projeto é um **port direto do `commonmark.js`**, a implementação de referência em JavaScript escrita por John MacFarlane. Por isso a estrutura de classes, os nomes e até os comentários espelham o código JavaScript.

O pacote foi usado por ferramentas de documentação do ecossistema Python, como o Read the Docs e o `recommonmark` (ponte entre Markdown e Sphinx), o que explica o renderizador de reStructuredText.

## 3. Tecnologias e versões de Python

| Aspecto | Situação no código legado |
|---|---|
| Linguagem | Python puro (somente biblioteca padrão em Python 3) |
| Versões declaradas no `setup.py` | Classificadores genéricos "Python :: 2" e "Python :: 3"; **não há `python_requires`** |
| Versões testadas no CI (`.travis.yml`) | 2.7, 3.5, 3.6, 3.7, 3.8 |
| Versões listadas no `tox.ini` | py26, py27, py33–py38, pypy, pypy3 |
| Versões citadas no README | 2.7, 3.5, 3.6, 3.7, 3.8 |
| Versão usada neste diagnóstico | **Python 3.13.18** — o pacote instala e passa nos 649 exemplos da spec, mas o `setuptools` emite avisos de depreciação (`description-file`, `tests_require`, wheel universal, classificador de licença) |
| Empacotamento | `setup.py` + `setup.cfg` (setuptools clássico), sem `pyproject.toml` |
| Integração contínua | Travis CI (`.travis.yml`, `dist: bionic`), serviço que o projeto não usa mais; não há GitHub Actions |
| Documentação | Sphinx (`docs/*.rst`) |
| Testes | `unittest` + `hypothesis` (testes baseados em propriedades) e um *runner* próprio para a spec |

## 4. Dependências

| Dependência | Tipo | Observação |
|---|---|---|
| `future>=0.14.0` | Execução, **somente em Python 2** (`python_version<"3"`) | Fornece `builtins` para Python 2. Em Python 3 o módulo `builtins` é nativo |
| `flake8==3.9.2` | Teste/lint | Versão fixada de 2021 |
| `hypothesis==4.24.4` | Teste | Versão fixada de 2019 (a atual é 6.x) |
| `setuptools` | Build | Implícita |

Em Python 3 o pacote não tem nenhuma dependência de execução, o que é um ponto forte e facilita a modernização.

## 5. Sinais de código legado

### 5.1 Compatibilidade com Python 2 (código morto em Python 3)

| Local | Sinal |
|---|---|
| Todos os módulos | `from __future__ import absolute_import, unicode_literals, division` |
| `dump.py:3`, `render/html.py:5`, `normalize_reference.py:16`, `tests/run_spec_tests.py:9` | `from builtins import str` / `chr` (pacote `future`) |
| `common.py:6-20`, `inlines.py:10-19` | Bloco `if sys.version_info >= (3, 0): if >= (3, 4) ... else ...` para escolher a função de *unescape* de HTML; está **duplicado** nos dois arquivos |
| `common.py:68-89` | `normalize_uri` com ramo `except UnicodeDecodeError` que só existe para contornar um erro do Python 2 (12 `re.sub` manuais) |
| `entitytrans.py` (2.353 linhas) | Cópia da implementação de `html.unescape` do Python 3.4, mantida para Python 2 e 3.0–3.3. **Cobertura de 0%** em Python 3 |
| `normalize_reference.py:20-29, 118-165` | *Shim* para builds UCS-2 do Python 2 e regex para planos suplementares Unicode |
| `cmark.py:12-14` | `reload(sys)` e `sys.setdefaultencoding('utf-8')` — o pylint acusa `undefined-variable` em Python 3 |
| `entitytrans.py:2322-2325` | Uso de `unichr` |
| `tests/run_spec_tests.py` | `raw_input` em ramo de Python 2 |
| 7 classes | Herança explícita de `object` (`class Parser(object)`) |
| `rst.py:36` | `super(ReStructuredTextRenderer, self)` em vez de `super()` |
| `setup.cfg` | `[bdist_wheel] universal = 1` (wheel py2+py3) |

### 5.2 Padrões herdados do port do commonmark.js

- **Nomes em camelCase misturados com snake_case**: `parseInline`, `processEmphasis`, `scanDelims`, `dumpAST`, `reHtmlBlockOpen` convivem com `incorporate_line`, `add_child`, `parse_list_marker`.
- **Abreviações herdadas do JS**: `t` (tipo do nó), `nxt`, `prv`, `cc`, `rv`, `ln`, `m2`, `res`.
- **Dicionários usados como objetos JS**: delimitadores (`inlines.py:330`), colchetes (`inlines.py:695`), `list_data` (`blocks.py:89`) e o retorno de `scanDelims` são `dict` com chaves livres, em vez de classes. Isso esconde um defeito real (ver diagnóstico, item D2).
- **Códigos de retorno numéricos (0/1/2)** nos métodos `continue_` dos blocos e nas funções de `BlockStarts`, documentados só em comentário (`blocks.py:418-424`).
- **Despacho dinâmico por string**: `Renderer.render` chama `getattr(self, node.t)`, e `Parser.blocks` é montado por reflexão, convertendo o nome de cada subclasse de `Block` de CamelCase para snake_case (`blocks.py:905-908`).
- **`NodeWalker.nxt()`** devolve `{'entering': ..., 'node': ...}` "para compatibilidade", imitando a API do JS, ao lado do protocolo de iterador Python.
- **Método `parse = parseInlines`** (`inlines.py:880`), um alias no estilo JS.

### 5.3 Outros sinais de envelhecimento

- Ferramental morto ou desatualizado: Travis CI, `tox` com py26/py33, `hypothesis` 4.x, `flake8` 3.x.
- Especificação CommonMark desatualizada (0.29).
- O *runner* da spec lê `spec.txt` por caminho relativo, então só funciona se executado na raiz do repositório.
- O `rst_tests.py` (13 testes) **não é executado** nem pelo `tox.ini` nem pelo `.travis.yml`.
- Cobertura de docstrings: só 50 das 187 funções/classes têm docstring (27%).

## 6. Principais funcionalidades

| Funcionalidade | Módulo(s) | Descrição |
|---|---|---|
| **Parsing de blocos** | `blocks.py` (`Parser`, `BlockStarts`, subclasses de `Block`) | Primeira fase: lê a entrada linha a linha e monta a árvore de blocos (parágrafos, títulos ATX/Setext, listas, citações, blocos de código indentados ou cercados, HTML, linhas horizontais). Também coleta as definições de referência de links (`refmap`) |
| **Parsing de inlines** | `inlines.py` (`InlineParser`) | Segunda fase: percorre parágrafos e títulos e converte o texto bruto em nós inline (ênfase, negrito, código, links, imagens, autolinks, entidades, HTML inline, quebras de linha). Usa pilhas de delimitadores e colchetes; tem modo "smart" para aspas tipográficas, travessões e reticências |
| **AST** | `node.py` (`Node`, `NodeWalker`) | Árvore duplamente encadeada com percurso em pré/pós-ordem (eventos *entering*/*exiting*) e normalização de nós de texto adjacentes |
| **Renderização HTML** | `render/renderer.py`, `render/html.py` | Percorre a AST e gera HTML. Opções: `safe` (omite HTML bruto e URLs perigosas), `sourcepos` (atributo `data-sourcepos`), `softbreak` |
| **Renderização RST** | `render/rst.py` | Gera reStructuredText para integração com Sphinx |
| **AST em JSON / texto** | `dump.py` (`dumpJSON`, `dumpAST`) | Exporta a árvore em JSON ou a imprime de forma indentada para depuração |
| **API de alto nível** | `main.py` (`commonmark(text, format)`) | Função única que aceita `html`, `json`, `ast` ou `rst` |
| **CLI** | `cmark.py` (comando `cmark`) | Lê de arquivo ou da entrada padrão; `-a` imprime a AST, `-aj` gera JSON, `-o` define o arquivo de saída |
| **Utilitários** | `common.py`, `normalize_reference.py`, `entitytrans.py` | Regex compartilhadas, escape/unescape de XML/HTML, normalização de URI e de rótulos de referência (*case folding* Unicode) |

## 7. Justificativa da escolha

1. **É legado de fato**: o projeto foi descontinuado oficialmente e substituído por outro (`markdown-it-py`). Há uma versão sucessora real para comparar.
2. **Tamanho adequado para uma pessoa**: cerca de 2.100 linhas de lógica relevante (`blocks.py` + `inlines.py` + renderizadores + `node.py`), sem contar a tabela de entidades.
3. **Rede de segurança pronta**: a especificação CommonMark traz 649 exemplos de entrada e saída esperada. Todos passam no baseline, então eles funcionam como **testes de caracterização** (Feathers), permitindo refatorar com confiança.
4. **Débito técnico mensurável e variado**: métodos longos com complexidade ciclomática de até 36, mistura de convenções de nomes, código morto de Python 2, acoplamento por convenção de strings entre parser e renderizador e, como se viu no diagnóstico, **defeitos reais não cobertos pela suíte**.
5. **Domínio conhecido**: Markdown é familiar e a saída HTML é fácil de demonstrar lado a lado (etapa 5).
6. **Sem dependências externas**: instala em segundos em Python 3.13, sem compilação nativa.
