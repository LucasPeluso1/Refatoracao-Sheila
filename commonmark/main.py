# 2014 - Bibek Kafle & Roland Shoemaker
# 2015-2017 - Nikolas Nyby
# Port of @jgm's commonmark.js implementation of the CommonMark spec.

# Basic usage:
#
# import commonmark
# parser = commonmark.Parser()
# renderer = commonmark.HtmlRenderer()
# print(renderer.render(parser.parse('Hello *world*')))

from commonmark.blocks import Parser
from commonmark.dump import dumpAST, dumpJSON, format_ast  # noqa: F401
from commonmark.render.html import HtmlRenderer
from commonmark.render.rst import ReStructuredTextRenderer

# Output format -> function that turns the AST into text.
RENDERERS = {
    'html': lambda ast: HtmlRenderer().render(ast),
    'json': dumpJSON,
    'ast': format_ast,
    'rst': lambda ast: ReStructuredTextRenderer().render(ast),
}


def commonmark(text, format="html"):
    """Render CommonMark into HTML, JSON, an AST outline or reStructuredText.

    Optional keyword arguments:
    format:     'html' (default), 'json', 'ast' or 'rst'

    >>> commonmark("*hello!*")
    '<p><em>hello!</em></p>\\n'
    """
    try:
        render = RENDERERS[format]
    except KeyError:
        raise ValueError("format must be 'html', 'json', 'ast' or 'rst'")
    return render(Parser().parse(text))
