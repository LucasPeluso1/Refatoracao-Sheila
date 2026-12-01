"""Testes unitários das funções extraídas ou alteradas na refatoração."""
import pytest

import commonmark
from commonmark.blocks import (
    BlockContinue, BlockQuote, BlockStart, CodeBlock, Paragraph, Parser)
from commonmark.inlines import InlineParser
from commonmark.node import Node
from commonmark.render.html import HtmlRenderer


def parser_on_line(line):
    """Um Parser posicionado no início de `line`, como incorporate_line faz."""
    parser = Parser()
    parser._start_line(line)
    parser.find_next_nonspace()
    return parser


# --- Refatoração 1: Substituir Literal Mágico (0/1/2 -> Enum) -------------

def test_enums_keep_the_old_numeric_values():
    assert [int(v) for v in BlockContinue] == [0, 1, 2]
    assert [int(v) for v in BlockStart] == [0, 1, 2]


def test_paragraph_continue_returns_enum():
    assert Paragraph.continue_(parser_on_line('texto'), None) \
        is BlockContinue.MATCHED
    assert Paragraph.continue_(parser_on_line(''), None) \
        is BlockContinue.NOT_MATCHED


def test_block_quote_continue_returns_enum():
    assert BlockQuote.continue_(parser_on_line('> citação'), None) \
        is BlockContinue.MATCHED
    assert BlockQuote.continue_(parser_on_line('fora'), None) \
        is BlockContinue.NOT_MATCHED


def test_closing_fence_consumes_the_line():
    fence = Node('code_block', [[1, 1], [0, 0]])
    fence.is_fenced, fence.fence_char, fence.fence_length = True, '`', 3
    fence.string_content = 'python\nprint(1)\n'
    parser = parser_on_line('```')
    assert CodeBlock.continue_(parser, fence) is BlockContinue.LINE_CONSUMED


@pytest.mark.parametrize('line,expected', [
    ('# título', BlockStart.LEAF),
    ('---', BlockStart.LEAF),
    ('> citação', BlockStart.CONTAINER),
    ('- item', BlockStart.CONTAINER),
    ('texto comum', BlockStart.NO_MATCH),
])
def test_try_block_starts(line, expected):
    parser = parser_on_line(line)
    assert parser._try_block_starts(parser.doc) == expected


# --- Refatoração 2: Extrair Método em incorporate_line ----------------------

def test_start_line_resets_state_and_replaces_nul():
    parser = Parser()
    parser.offset, parser.column = 7, 9
    parser._start_line('a\0b')
    assert (parser.offset, parser.column, parser.line_number) == (0, 0, 1)
    assert parser.current_line == 'a�b'


def test_match_open_containers_returns_none_on_closing_fence():
    parser = Parser()
    parser.incorporate_line('```')
    parser.incorporate_line('code')
    parser._start_line('```')
    assert parser._match_open_containers() is None


def test_match_open_containers_stops_at_last_matching_block():
    parser = Parser()
    parser.incorporate_line('> citação')
    parser._start_line('fora da citação')
    assert parser._match_open_containers() is parser.doc


def test_ignores_blank_line_in_block_quote_and_fenced_code():
    parser = Parser()
    quote = Node('block_quote', [[1, 1], [0, 0]])
    fenced = Node('code_block', [[1, 1], [0, 0]])
    fenced.is_fenced = True
    paragraph = Node('paragraph', [[1, 1], [0, 0]])
    assert parser._ignores_blank_line(quote)
    assert parser._ignores_blank_line(fenced)
    assert not parser._ignores_blank_line(paragraph)


def test_closes_html_block_only_for_types_1_to_5():
    parser = parser_on_line('-->')
    comment = Node('html_block', [[1, 1], [0, 0]])
    comment.html_block_type = 2
    assert parser._closes_html_block(comment)
    div = Node('html_block', [[1, 1], [0, 0]])
    div.html_block_type = 6
    assert not parser._closes_html_block(div)


def test_lazy_paragraph_continuation_still_works():
    assert commonmark.commonmark('> a\nb\n') == \
        '<blockquote>\n<p>a\nb</p>\n</blockquote>\n'


# --- Refatoração 3: tabela de despacho em parseInline -----------------------

@pytest.mark.parametrize('source,node_type', [
    ('`código`', 'code'),
    ('*ênfase*', 'emph'),
    ('[link](/url)', 'link'),
    ('![img](/a.png)', 'image'),
    ('<https://ex.com>', 'link'),
    ('a <span>', 'html_inline'),
    ('&amp;', 'text'),
    ('texto', 'text'),
])
def test_dispatch_table_picks_the_right_parser(source, node_type):
    paragraph = commonmark.Parser().parse(source + '\n').first_child
    children = []
    child = paragraph.first_child
    while child:
        children.append(child.t)
        child = child.nxt
    assert node_type in children


def test_every_special_character_has_a_parser():
    assert set(InlineParser().inline_parsers) == set('\n\\`*_\'"[!]<&')


def test_smart_quotes_only_with_option():
    plain = commonmark.Parser().parse('"a"\n')
    smart = commonmark.Parser({'smart': True}).parse('"a"\n')
    assert HtmlRenderer().render(plain) == '<p>&quot;a&quot;</p>\n'
    assert HtmlRenderer().render(smart) == '<p>“a”</p>\n'


# --- Correção D1: título descartado em definição de referência -------------

def test_d1_title_not_at_line_end_is_discarded():
    html = commonmark.commonmark('[foo]: /url\n"title" ok\n\n[foo]\n')
    assert '<a href="/url">foo</a>' in html
    assert 'title="title"' not in html


def test_d1_title_at_line_end_is_kept():
    html = commonmark.commonmark('[foo]: /url "title"\n\n[foo]\n')
    assert '<a href="/url" title="title">foo</a>' in html


# --- Correção D3: argumentos padrão mutáveis --------------------------------

def test_d3_html_renderer_does_not_modify_callers_options():
    options = {'safe': True}
    HtmlRenderer(options)
    assert options == {'safe': True}


def test_d3_renderers_do_not_share_options():
    first, second = HtmlRenderer(), HtmlRenderer()
    first.options['softbreak'] = '<br />'
    assert second.options['softbreak'] == '\n'


def test_d3_parsers_do_not_share_options():
    assert Parser().options is not Parser().options
    assert InlineParser().options is not InlineParser().options
