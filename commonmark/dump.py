import json
from commonmark.node import is_container


# Node attributes exported to JSON, when they have a value.
JSON_FIELDS = ('literal', 'string_content', 'title', 'info', 'destination',
               'list_data')


def prepare(obj, topnode=False):
    """Return the AST as a list with one nested dict per node.

    This removes circular references (parent, prv, nxt) and allows us to
    output JSON. Containers get a 'children' list, in document order.
    topnode is unused and kept only for backwards compatibility.
    """
    return [_node_to_dict(obj)]


def _node_to_dict(node):
    rep = {'type': node.t}
    for field in JSON_FIELDS:
        value = getattr(node, field)
        if value:
            rep[field] = value
    if is_container(node):
        rep['children'] = []
        child = node.first_child
        while child is not None:
            rep['children'].append(_node_to_dict(child))
            child = child.nxt
    return rep


def dumpJSON(obj):
    """Output the AST in JSON form (the AST itself is not modified)."""
    return json.dumps(prepare(obj), indent=4, sort_keys=True)


# Node attributes shown by dumpAST, in order: (label, attribute).
AST_FIELDS = (
    ('Title', 'title'),
    ('Info', 'info'),
    ('Destination', 'destination'),
    ('Open', 'is_open'),
    ('Last line blank', 'last_line_blank'),
    ('Sourcepos', 'sourcepos'),
    ('String content', 'string_content'),
    ('Literal', 'literal'),
)
LIST_DATA_FIELDS = ('type', 'bullet_char', 'start', 'delimiter', 'padding',
                    'marker_offset')


def format_ast(node, ind=0):
    """Return a readable, indented outline of the AST rooted at node."""
    return '\n'.join(_ast_lines(node, ind)) + '\n'


def _ast_lines(node, ind):
    prefix = ('\t' * ind) + '-> ' if ind else ''
    detail = '\t' + prefix
    lines = [prefix + '[' + node.t + ']']
    for label, attribute in AST_FIELDS:
        value = getattr(node, attribute)
        if value:
            lines.append(detail + label + ': ' + str(value))
    if node.list_data.get('type'):
        lines.append(detail + 'List Data: ')
        for key in LIST_DATA_FIELDS:
            value = node.list_data.get(key)
            if value:
                lines.append('\t' + detail + '[%s] = %s' % (key, value))
    if node.first_child is not None:
        lines.append(detail + 'Children:')
        child = node.first_child
        while child is not None:
            lines.extend(_ast_lines(child, ind + 2))
            child = child.nxt
    return lines


def dumpAST(obj, ind=0, topnode=False):
    """Print out a block/entire AST (topnode is kept for compatibility)."""
    print(format_ast(obj, ind), end='')
