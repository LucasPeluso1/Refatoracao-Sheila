"""Testes dos defeitos corrigidos depois da entrega (D2, D10, D11...).

Cada teste foi escrito antes da correção e falhava na versão legada.
"""
import pytest

import commonmark
from commonmark.inlines import InlineParser
from commonmark.render.html import potentially_unsafe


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


# --- D10: título no RST (sublinhado e títulos sem texto inicial) ----------

def rst(markdown):
    return commonmark.commonmark(markdown, 'rst')


def test_d10_sublinhado_cobre_o_titulo_inteiro():
    assert rst('# foo *bar*\n') == '\nfoo *bar*\n#########\n'


def test_d10_titulo_que_comeca_com_enfase():
    assert rst('# *foo*\n') == '\n*foo*\n#####\n'


def test_d10_titulo_vazio_nao_quebra():
    assert rst('#\n') == '\n\n\n'


def test_d10_titulo_que_comeca_com_link():
    assert rst('# [Foo]\n\n[foo]: /u\n') == '\n`Foo </u>`_\n###########\n'


def test_d10_titulo_simples_nao_muda():
    assert rst('# simples\n') == '\nsimples\n#######\n'


# --- D4: regex de protocolo perigoso só ancorava a 1ª alternativa ---------

@pytest.mark.parametrize('url', [
    'javascript:alert(1)', 'JavaScript:alert(1)', 'vbscript:msgbox',
    'file:///etc/passwd', 'data:text/html,<b>x</b>',
])
def test_d4_protocolos_perigosos_continuam_bloqueados(url):
    assert potentially_unsafe(url)


@pytest.mark.parametrize('url', [
    'http://ex.com/?q=data:x', 'https://ex.com/file:1',
    'http://ex.com/vbscript:', 'data:image/png;base64,AAAA', '/local',
])
def test_d4_urls_seguras_nao_sao_bloqueadas(url):
    assert not potentially_unsafe(url)


def test_d4_modo_safe_mantem_link_seguro_com_data_no_meio():
    ast = commonmark.Parser().parse('[x](http://ex.com/?q=data:x)\n')
    html = commonmark.HtmlRenderer({'safe': True}).render(ast)
    assert 'href="http://ex.com/?q=data:x"' in html


# --- D5: dumpJSON achatava a árvore e repetia o documento ------------------

def arvore_json(markdown):
    import json
    return json.loads(commonmark.commonmark(markdown, 'json'))


def test_d5_json_tem_uma_unica_raiz():
    arvore = arvore_json('> *a*\n')
    assert [no['type'] for no in arvore] == ['document']


def test_d5_json_preserva_o_aninhamento():
    documento = arvore_json('> *a*\n')[0]
    citacao = documento['children'][0]
    paragrafo = citacao['children'][0]
    enfase = paragrafo['children'][0]
    assert (citacao['type'], paragrafo['type'], enfase['type']) == \
        ('block_quote', 'paragraph', 'emph')
    assert enfase['children'] == [{'type': 'text', 'literal': 'a'}]


def test_d5_json_irmaos_ficam_no_mesmo_nivel():
    documento = arvore_json('# t\n\ntexto\n')[0]
    assert [no['type'] for no in documento['children']] == \
        ['heading', 'paragraph']


# --- D6: dumpAST imprimia campos vazios, nós repetidos e sem hierarquia ---

def ast_texto(markdown):
    import contextlib
    import io
    saida = io.StringIO()
    with contextlib.redirect_stdout(saida):
        commonmark.dumpAST(commonmark.Parser().parse(markdown))
    return saida.getvalue()


def test_d6_cada_no_aparece_uma_vez():
    texto = ast_texto('> *a*\n')
    for tipo in ('[document]', '[block_quote]', '[paragraph]', '[emph]',
                 '[text]'):
        assert texto.count(tipo) == 1, tipo


def test_d6_filhos_ficam_mais_indentados_que_o_pai():
    linhas = ast_texto('> *a*\n').splitlines()

    def indentacao(tipo):
        linha = next(item for item in linhas if item.endswith(tipo))
        return len(linha) - len(linha.lstrip('\t'))

    assert indentacao('[document]') < indentacao('[block_quote]') < \
        indentacao('[paragraph]') < indentacao('[emph]') < \
        indentacao('[text]')


def test_d6_nao_imprime_campos_vazios_nem_info_duplicado():
    texto = ast_texto('texto\n')
    assert 'Title: \n' not in texto
    assert 'Destination: \n' not in texto
    assert texto.count('Info:') == 0


def test_d6_folha_nao_tem_children():
    linhas = ast_texto('texto\n').splitlines()
    indice = next(i for i, linha in enumerate(linhas)
                  if linha.endswith('[text]'))
    assert not any('Children:' in linha for linha in linhas[indice:])


# --- D7: commonmark(): mensagem de erro, docstring e formato 'ast' --------

def test_d7_mensagem_de_erro_lista_todos_os_formatos():
    with pytest.raises(ValueError) as erro:
        commonmark.commonmark('x', 'pdf')
    assert "'rst'" in str(erro.value)


def test_d7_exemplo_da_docstring_esta_correto():
    import doctest
    import commonmark.main
    falhas, total = doctest.testmod(commonmark.main)
    assert total >= 1 and falhas == 0


def test_d7_formato_ast_retorna_texto_em_vez_de_imprimir(capsys):
    resultado = commonmark.commonmark('texto\n', 'ast')
    assert capsys.readouterr().out == ''
    assert resultado.startswith('[document]')


# --- D8: o RST descartava em silêncio linhas horizontais e HTML ------------

def html_do_rst(markdown):
    """Converte o RST gerado em HTML com o docutils e falha se houver aviso."""
    import io
    docutils_core = pytest.importorskip('docutils.core')
    avisos = io.StringIO()
    html = docutils_core.publish_string(
        rst(markdown), writer='html',
        settings_overrides={'warning_stream': avisos, 'report_level': 1})
    assert avisos.getvalue() == ''
    return html.decode('utf-8')


def test_d8_linha_horizontal_vira_transicao_rst():
    assert '----' in rst('a\n\n---\n\nb\n')
    assert '<hr' in html_do_rst('a\n\n---\n\nb\n')


def test_d8_bloco_html_vira_diretiva_raw():
    assert '.. raw:: html' in rst('<div>x</div>\n')
    assert '<div>x</div>' in html_do_rst('a\n\n<div>x</div>\n')


def test_d8_html_inline_nao_e_descartado():
    assert rst('b <span>c</span>\n') == '\nb <span>c</span>\n'
