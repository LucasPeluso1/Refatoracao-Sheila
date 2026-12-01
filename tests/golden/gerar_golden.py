"""Gera o golden master das saídas que a spec não verifica (RST, JSON, AST).

Uso (na raiz do repositório):
    python tests/golden/gerar_golden.py CAMINHO_DO_PACOTE

CAMINHO_DO_PACOTE é a pasta que contém o pacote `commonmark` a caracterizar.
Para fixar o comportamento legado, aponte para um checkout da tag v-legado:
    git worktree add ../legado v-legado
    python tests/golden/gerar_golden.py ../legado

As entradas são os 649 exemplos de spec.txt e commonmark/tests/test.md.
Exceções também são registradas: fazem parte do comportamento caracterizado.
"""
import contextlib
import io
import json
import pathlib
import sys

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent.parent


def carregar_entradas():
    sys.path.insert(0, str(RAIZ / 'tests'))
    from test_spec import load_examples
    entradas = {}
    for param in load_examples():
        markdown, _html = param.values
        entradas[param.id.split('-')[0]] = markdown.replace('→', '\t')
    texto = (RAIZ / 'commonmark' / 'tests' / 'test.md').read_text('utf-8')
    entradas['test.md'] = texto
    return entradas


def capturar(funcao):
    try:
        saida = io.StringIO()
        with contextlib.redirect_stdout(saida):
            retorno = funcao()
        return retorno if retorno is not None else saida.getvalue()
    except Exception as erro:  # noqa: BLE001 - faz parte da caracterização
        return 'EXCECAO: %s: %s' % (type(erro).__name__, erro)


def main(pacote):
    sys.path.insert(0, str(pathlib.Path(pacote).resolve()))
    import commonmark
    print('caracterizando', commonmark.__file__)
    entradas = carregar_entradas()
    formatos = {
        'rst': lambda md: commonmark.commonmark(md, 'rst'),
        'json': lambda md: commonmark.commonmark(md, 'json'),
        'ast': lambda md: commonmark.dumpAST(commonmark.Parser().parse(md)),
    }
    for nome, funcao in formatos.items():
        resultado = {chave: capturar(lambda: funcao(md))
                     for chave, md in entradas.items()}
        destino = AQUI / ('%s.json' % nome)
        destino.write_text(json.dumps(resultado, ensure_ascii=False,
                                      indent=1, sort_keys=True), 'utf-8')
        excecoes = sum(v.startswith('EXCECAO') for v in resultado.values())
        print('%s: %d saídas (%d exceções) -> %s'
              % (nome, len(resultado), excecoes, destino.name))


if __name__ == '__main__':
    main(sys.argv[1])
