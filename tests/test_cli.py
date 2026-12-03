"""Testes de caracterização da CLI (python -m commonmark.cmark)."""
import json
import pathlib
import subprocess
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
EXEMPLO = '# Título\n\nTexto com *ênfase*.\n'


def cmark(*args, entrada=EXEMPLO):
    return subprocess.run(
        [sys.executable, '-m', 'commonmark.cmark', *args],
        input=entrada, capture_output=True, text=True, cwd=RAIZ,
        encoding='utf-8', check=True).stdout


def test_cli_le_stdin_e_gera_html():
    assert cmark() == '<h1>Título</h1>\n<p>Texto com <em>ênfase</em>.</p>\n'


def test_cli_le_arquivo(tmp_path):
    arquivo = tmp_path / 'entrada.md'
    arquivo.write_text(EXEMPLO, encoding='utf-8')
    assert cmark(str(arquivo)).startswith('<h1>Título</h1>')


def test_cli_json():
    arvore = json.loads(cmark('-aj'))
    assert arvore[0]['type'] == 'document'


def test_cli_ast_imprime_arvore():
    saida = cmark('-a')
    assert '[document]' in saida
    assert '[heading]' in saida


def test_cli_grava_html_em_arquivo(tmp_path):
    destino = tmp_path / 'saida.html'
    assert cmark('-o', str(destino)) == ''
    assert destino.read_text(encoding='utf-8').startswith('<h1>Título</h1>')


def test_d9_cli_respeita_o_arquivo_de_saida_com_ast(tmp_path):
    destino = tmp_path / 'saida.txt'
    assert cmark('-a', '-o', str(destino)) == ''
    assert '[document]' in destino.read_text(encoding='utf-8')


def test_d12_cli_usa_utf8_mesmo_com_console_em_outra_codificacao(tmp_path):
    """No Windows o console usa cp1252: a CLI deve ler e escrever UTF-8."""
    import os
    destino = tmp_path / 'saida.html'
    ambiente = dict(os.environ, PYTHONIOENCODING='cp1252')
    saida = subprocess.run(
        [sys.executable, '-m', 'commonmark.cmark'],
        input=EXEMPLO.encode('utf-8'), capture_output=True, cwd=RAIZ,
        env=ambiente, check=True).stdout
    assert saida.decode('utf-8').startswith('<h1>Título</h1>')
    subprocess.run(
        [sys.executable, '-m', 'commonmark.cmark', '-o', str(destino)],
        input=EXEMPLO.encode('utf-8'), cwd=RAIZ, env=ambiente, check=True)
    assert destino.read_text(encoding='utf-8').startswith('<h1>Título</h1>')
