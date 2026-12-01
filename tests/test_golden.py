"""Testes de caracterização (golden master) das saídas RST, JSON e AST.

A suíte da spec só verifica HTML. Estes testes fixam as outras saídas no
comportamento da versão legada (tag v-legado), gerado por
tests/golden/gerar_golden.py. Quando um defeito destas saídas é corrigido de
propósito, o caso muda de categoria: sai de CONGELADO e ganha um teste
próprio em test_correcoes.py, e o arquivo golden é regenerado.
"""
import json
import pathlib
import sys

import pytest

import commonmark

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI / 'golden'))
from gerar_golden import capturar, carregar_entradas  # noqa: E402

ENTRADAS = carregar_entradas()
FORMATOS = {
    'rst': lambda md: commonmark.commonmark(md, 'rst'),
    'json': lambda md: commonmark.commonmark(md, 'json'),
    'ast': lambda md: commonmark.dumpAST(commonmark.Parser().parse(md)),
}


def casos():
    for formato in FORMATOS:
        golden = json.loads(
            (AQUI / 'golden' / ('%s.json' % formato)).read_text('utf-8'))
        for chave, markdown in ENTRADAS.items():
            yield pytest.param(formato, markdown, golden[chave],
                               id='%s-%s' % (formato, chave))


@pytest.mark.parametrize('formato,markdown,esperado', list(casos()))
def test_saida_igual_a_versao_legada(formato, markdown, esperado):
    assert capturar(lambda: FORMATOS[formato](markdown)) == esperado


SMART = json.loads((AQUI / 'golden' / 'smart.json').read_text('utf-8'))


@pytest.mark.parametrize('markdown,esperado', list(SMART.items()))
def test_modo_smart_igual_a_versao_legada(markdown, esperado):
    """Aspas e travessões tipográficos: a spec não cobre o modo smart."""
    ast = commonmark.Parser({'smart': True}).parse(markdown + '\n')
    assert commonmark.HtmlRenderer({'smart': True}).render(ast) == esperado


REFERENCIAS = json.loads(
    (AQUI / 'golden' / 'referencias.json').read_text('utf-8'))


@pytest.mark.parametrize('markdown,esperado', list(REFERENCIAS.items()))
def test_links_e_referencias_iguais_a_versao_legada(markdown, esperado):
    """Casos-limite de destinos e definições de referência."""
    assert commonmark.commonmark(markdown) == esperado
