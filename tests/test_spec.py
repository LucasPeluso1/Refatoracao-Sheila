"""Suíte da especificação CommonMark como teste de caracterização (pytest).

Cada exemplo de spec.txt vira um caso de teste. Equivale ao runner legado
commonmark/tests/run_spec_tests.py, mas funciona a partir de qualquer pasta.
"""
import pathlib
import re

import pytest

from commonmark.blocks import Parser
from commonmark.render.html import HtmlRenderer

SPEC = pathlib.Path(__file__).resolve().parent.parent / 'spec.txt'
TAB = '→'


def load_examples():
    text = SPEC.read_text(encoding='utf-8').replace('\r\n', '\n')
    text = re.sub(r'^<!-- END TESTS -->(.|\n)*', '', text, flags=re.M)
    pattern = re.compile(
        r'^`{32} example\n([\s\S]*?)^\.\n([\s\S]*?)^`{32}$|^#{1,6} *(.*)$',
        re.M)
    examples, section = [], ''
    for markdown, html, heading in pattern.findall(text):
        if heading:
            section = heading
        else:
            examples.append(pytest.param(
                markdown, html, id='%d-%s' % (len(examples) + 1, section)))
    return examples


EXAMPLES = load_examples()


def test_spec_has_649_examples():
    assert len(EXAMPLES) == 649


@pytest.mark.parametrize('markdown,expected', EXAMPLES)
def test_spec_example(markdown, expected):
    ast = Parser().parse(markdown.replace(TAB, '\t'))
    actual = HtmlRenderer().render(ast)
    assert actual.replace('\t', TAB) == expected
