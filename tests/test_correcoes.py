"""Testes dos defeitos corrigidos depois da entrega (D2, D10, D11...).

Cada teste foi escrito antes da correção e falhava na versão legada.
"""
import commonmark
from commonmark.inlines import InlineParser


# --- D2: chave bracketAfter gravada e bracket_after lida ------------------

def test_d2_bracket_after_e_marcado_quando_outro_colchete_abre():
    parser = InlineParser()
    parser.addBracket(node=None, index=1, image=False)
    primeiro = parser.brackets
    parser.addBracket(node=None, index=5, image=False)
    assert primeiro.bracket_after is True
    assert parser.brackets.bracket_after is False


def test_d2_colchete_interno_nao_vira_referencia():
    html = commonmark.commonmark('[foo [bar]]\n\n[foo [bar]]: /url\n')
    assert '<a' not in html


# --- D11: link inline que não fecha deve voltar a posição -------------------

def test_d11_link_inline_incompleto_nao_engole_texto():
    html = commonmark.commonmark('[a](/u [b]\n\n[b]: /bdest\n')
    assert html == '<p>[a](/u <a href="/bdest">b</a></p>\n'


def test_d11_link_inline_incompleto_com_titulo():
    html = commonmark.commonmark('[a](/u "t" [b]\n\n[b]: /bdest\n')
    assert html == '<p>[a](/u &quot;t&quot; <a href="/bdest">b</a></p>\n'


def test_d11_link_inline_completo_continua_funcionando():
    assert commonmark.commonmark('[a](/u "t")\n') == \
        '<p><a href="/u" title="t">a</a></p>\n'
