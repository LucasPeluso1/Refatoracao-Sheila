import re
from enum import IntEnum

from commonmark import common
from commonmark.common import unescape_string
from commonmark.inlines import InlineParser
from commonmark.node import Node


CODE_INDENT = 4


class BlockContinue(IntEnum):
    """Result of Block.continue_: can an open block continue on this line?"""
    MATCHED = 0        # the line continues the block
    NOT_MATCHED = 1    # the block does not continue; close it
    LINE_CONSUMED = 2  # the line was fully consumed (closing code fence)


class BlockStart(IntEnum):
    """Result of a BlockStarts function: did the line open a new block?"""
    NO_MATCH = 0   # nothing started here
    CONTAINER = 1  # a container block started; keep looking for more
    LEAF = 2       # a leaf block started; stop looking


reHtmlBlockOpen = [
    re.compile(r'.'),  # dummy for 0
    re.compile(r'^<(?:script|pre|style)(?:\s|>|$)', re.IGNORECASE),
    re.compile(r'^<!--'),
    re.compile(r'^<[?]'),
    re.compile(r'^<![A-Z]'),
    re.compile(r'^<!\[CDATA\['),
    re.compile(
        r'^<[/]?(?:address|article|aside|base|basefont|blockquote|body|'
        r'caption|center|col|colgroup|dd|details|dialog|dir|div|dl|dt|'
        r'fieldset|figcaption|figure|footer|form|frame|frameset|h1|head|'
        r'header|hr|html|iframe|legend|li|link|main|menu|menuitem|'
        r'nav|noframes|ol|optgroup|option|p|param|section|source|title|'
        r'summary|table|tbody|td|tfoot|th|thead|title|tr|track|ul)'
        r'(?:\s|[/]?[>]|$)',
        re.IGNORECASE),
    re.compile(
        '^(?:' + common.OPENTAG + '|' + common.CLOSETAG + ')\\s*$',
        re.IGNORECASE),
]
reHtmlBlockClose = [
    re.compile(r'.'),  # dummy for 0
    re.compile(r'<\/(?:script|pre|style)>', re.IGNORECASE),
    re.compile(r'-->'),
    re.compile(r'\?>'),
    re.compile(r'>'),
    re.compile(r'\]\]>'),
]
reThematicBreak = re.compile(
    r'^(?:(?:\*[ \t]*){3,}|(?:_[ \t]*){3,}|(?:-[ \t]*){3,})[ \t]*$')
reMaybeSpecial = re.compile(r'^[#`~*+_=<>0-9-]')
reNonSpace = re.compile(r'[^ \t\f\v\r\n]')
reBulletListMarker = re.compile(r'^[*+-]')
reOrderedListMarker = re.compile(r'^(\d{1,9})([.)])')
reATXHeadingMarker = re.compile(r'^#{1,6}(?:[ \t]+|$)')
reCodeFence = re.compile(r'^`{3,}(?!.*`)|^~{3,}')
reClosingCodeFence = re.compile(r'^(?:`{3,}|~{3,})(?= *$)')
reSetextHeadingLine = re.compile(r'^(?:=+|-+)[ \t]*$')
reLineEnding = re.compile(r'\r\n|\n|\r')


def is_blank(s):
    """Returns True if string contains only space characters."""
    return re.search(reNonSpace, s) is None


def is_space_or_tab(s):
    return s in (' ', '\t')


def peek(ln, pos):
    if pos < len(ln):
        return ln[pos]
    else:
        return None


def ends_with_blank_line(block):
    """ Returns true if block ends with a blank line,
    descending if needed into lists and sublists."""
    while block:
        if block.last_line_blank:
            return True
        if not block.last_line_checked and \
                block.t in ('list', 'item'):
            block.last_line_checked = True
            block = block.last_child
        else:
            block.last_line_checked = True
            break

    return False


def parse_list_marker(parser, container):
    """ Parse a list marker and return data on the marker (type,
    start, delimiter, bullet character, padding) or None."""
    if parser.indent >= 4:
        return None
    match = _match_list_marker(
        parser.current_line[parser.next_nonspace:], container, parser.indent)
    if match is None:
        return None
    data, marker = match

    # make sure we have spaces after
    after_marker = parser.next_nonspace + len(marker)
    if peek(parser.current_line, after_marker) not in (None, '\t', ' '):
        return None

    # if it interrupts paragraph, make sure first line isn't blank
    if container.t == 'paragraph' and \
            is_blank(parser.current_line[after_marker:]):
        return None

    # we've got a match! advance offset and calculate padding
    parser.advance_next_nonspace()  # to start of marker
    parser.advance_offset(len(marker), True)  # to end of marker
    data['padding'] = len(marker) + _consume_spaces_after_marker(parser)
    return data


def _match_list_marker(rest, container, marker_offset):
    """Match a bullet or ordered list marker at the start of rest.

    Returns (list data, marker text) or None.
    """
    data = {
        'type': None,
        'tight': True,  # lists are tight by default
        'bullet_char': None,
        'start': None,
        'delimiter': None,
        'padding': None,
        'marker_offset': marker_offset,
    }
    m = re.search(reBulletListMarker, rest)
    if m:
        data['type'] = 'bullet'
        data['bullet_char'] = m.group()[0]
        return data, m.group()
    m = re.search(reOrderedListMarker, rest)
    # an ordered list can only interrupt a paragraph if it starts with 1
    if m and (container.t != 'paragraph' or m.group(1) == '1'):
        data['type'] = 'ordered'
        data['start'] = int(m.group(1))
        data['delimiter'] = m.group(2)
        return data, m.group()
    return None


def _consume_spaces_after_marker(parser):
    """Advance over the spaces after a list marker.

    Returns how many of them belong to the marker's padding: all of them
    (1 to 4), or just 1 when there are none, 5 or more (indented code) or
    the item is blank.
    """
    start_column = parser.column
    start_offset = parser.offset
    while True:
        parser.advance_offset(1, True)
        nextc = peek(parser.current_line, parser.offset)
        if not (parser.column - start_column < 5 and is_space_or_tab(nextc)):
            break
    blank_item = peek(parser.current_line, parser.offset) is None
    spaces_after_marker = parser.column - start_column
    if 1 <= spaces_after_marker < 5 and not blank_item:
        return spaces_after_marker

    # rewind: the content starts one space after the marker
    parser.column = start_column
    parser.offset = start_offset
    if is_space_or_tab(peek(parser.current_line, parser.offset)):
        parser.advance_offset(1, True)
    return 1


def lists_match(list_data, item_data):
    """
    Returns True if the two list items are of the same type,
    with the same delimiter and bullet character.  This is used
    in agglomerating list items into lists.
    """
    return list_data.get('type') == item_data.get('type') and \
        list_data.get('delimiter') == item_data.get('delimiter') and \
        list_data.get('bullet_char') == item_data.get('bullet_char')


def is_closing_fence(parser, container):
    """True if the current line closes the fenced code block container:
    at most 3 spaces of indent, then at least as many fence characters
    as the opening fence, then only spaces."""
    line = parser.current_line
    start = parser.next_nonspace
    if parser.indent > 3 or start >= len(line) or \
            line[start] != container.fence_char:
        return False
    match = re.search(reClosingCodeFence, line[start:])
    return match is not None and len(match.group()) >= container.fence_length


class Block:
    """Behaviour of one block type. Subclasses override only what differs.

    By default a block holds a single line (like a heading), has nothing
    to do when finalized and cannot contain other blocks.
    """
    accepts_lines = False

    @staticmethod
    def continue_(parser=None, container=None):
        return BlockContinue.NOT_MATCHED

    @staticmethod
    def finalize(parser=None, block=None):
        return

    @staticmethod
    def can_contain(t):
        return False


class Document(Block):
    @staticmethod
    def continue_(parser=None, container=None):
        return BlockContinue.MATCHED

    @staticmethod
    def can_contain(t):
        return t != 'item'


class List(Block):
    @staticmethod
    def continue_(parser=None, container=None):
        return BlockContinue.MATCHED

    @staticmethod
    def finalize(parser=None, block=None):
        item = block.first_child
        while item:
            # check for non-final list item ending with blank line:
            if ends_with_blank_line(item) and item.nxt:
                block.list_data['tight'] = False
                break
            # recurse into children of list item, to see if there are
            # spaces between any of them:
            subitem = item.first_child
            while subitem:
                if ends_with_blank_line(subitem) and \
                   (item.nxt or subitem.nxt):
                    block.list_data['tight'] = False
                    break
                subitem = subitem.nxt
            item = item.nxt

    @staticmethod
    def can_contain(t):
        return t == 'item'


class BlockQuote(Block):
    @staticmethod
    def continue_(parser=None, container=None):
        ln = parser.current_line
        if not parser.indented and peek(ln, parser.next_nonspace) == '>':
            parser.advance_next_nonspace()
            parser.advance_offset(1, False)
            if is_space_or_tab(peek(ln, parser.offset)):
                parser.advance_offset(1, True)
        else:
            return BlockContinue.NOT_MATCHED
        return BlockContinue.MATCHED

    @staticmethod
    def can_contain(t):
        return t != 'item'


class Item(Block):
    @staticmethod
    def continue_(parser=None, container=None):
        if parser.blank:
            if container.first_child is None:
                # Blank line after empty list item
                return BlockContinue.NOT_MATCHED
            else:
                parser.advance_next_nonspace()
        elif parser.indent >= (container.list_data['marker_offset'] +
                               container.list_data['padding']):
            parser.advance_offset(
                container.list_data['marker_offset'] +
                container.list_data['padding'], True)
        else:
            return BlockContinue.NOT_MATCHED
        return BlockContinue.MATCHED

    @staticmethod
    def can_contain(t):
        return t != 'item'


class Heading(Block):
    """A heading never spans more than one line (all defaults)."""


class ThematicBreak(Block):
    """A thematic break never spans more than one line (all defaults)."""


class CodeBlock(Block):
    accepts_lines = True

    @staticmethod
    def continue_(parser=None, container=None):
        if container.is_fenced:
            return CodeBlock._continue_fenced(parser, container)
        return CodeBlock._continue_indented(parser)

    @staticmethod
    def _continue_fenced(parser, container):
        if is_closing_fence(parser, container):
            # closing fence - we're at end of line, so we can return
            parser.finalize(container, parser.line_number)
            return BlockContinue.LINE_CONSUMED
        # skip optional spaces of fence offset
        i = container.fence_offset
        while i > 0 and is_space_or_tab(
                peek(parser.current_line, parser.offset)):
            parser.advance_offset(1, True)
            i -= 1
        return BlockContinue.MATCHED

    @staticmethod
    def _continue_indented(parser):
        if parser.indent >= CODE_INDENT:
            parser.advance_offset(CODE_INDENT, True)
        elif parser.blank:
            parser.advance_next_nonspace()
        else:
            return BlockContinue.NOT_MATCHED
        return BlockContinue.MATCHED

    @staticmethod
    def finalize(parser=None, block=None):
        if block.is_fenced:
            # first line becomes info string
            content = block.string_content
            newline_pos = content.index('\n')
            first_line = content[0:newline_pos]
            rest = content[newline_pos + 1:]
            block.info = unescape_string(first_line.strip())
            block.literal = rest
        else:
            # indented
            block.literal = re.sub(r'(\n *)+$', '\n', block.string_content)

        block.string_content = None


class HtmlBlock(Block):
    accepts_lines = True

    @staticmethod
    def continue_(parser=None, container=None):
        if parser.blank and (container.html_block_type == 6 or
                             container.html_block_type == 7):
            return BlockContinue.NOT_MATCHED
        else:
            return BlockContinue.MATCHED

    @staticmethod
    def finalize(parser=None, block=None):
        block.literal = re.sub(r'(\n *)+$', '', block.string_content)
        # allow GC
        block.string_content = None


class Paragraph(Block):
    accepts_lines = True

    @staticmethod
    def continue_(parser=None, container=None):
        if parser.blank:
            return BlockContinue.NOT_MATCHED
        return BlockContinue.MATCHED

    @staticmethod
    def finalize(parser=None, block=None):
        has_reference_defs = False

        # try parsing the beginning as link reference definitions:
        while peek(block.string_content, 0) == '[':
            pos = parser.inline_parser.parseReference(
                block.string_content, parser.refmap)
            if not pos:
                break
            block.string_content = block.string_content[pos:]
            has_reference_defs = True
        if has_reference_defs and is_blank(block.string_content):
            block.unlink()


class BlockStarts:
    """Block start functions. Each one returns a BlockStart value."""
    METHODS = [
        'block_quote',
        'atx_heading',
        'fenced_code_block',
        'html_block',
        'setext_heading',
        'thematic_break',
        'list_item',
        'indented_code_block',
    ]

    @staticmethod
    def block_quote(parser, container=None):
        if not parser.indented and \
           peek(parser.current_line, parser.next_nonspace) == '>':
            parser.advance_next_nonspace()
            parser.advance_offset(1, False)
            # optional following space
            if is_space_or_tab(peek(parser.current_line, parser.offset)):
                parser.advance_offset(1, True)
            parser.close_unmatched_blocks()
            parser.add_child('block_quote', parser.next_nonspace)
            return BlockStart.CONTAINER

        return BlockStart.NO_MATCH

    @staticmethod
    def atx_heading(parser, container=None):
        if not parser.indented:
            m = re.search(reATXHeadingMarker,
                          parser.current_line[parser.next_nonspace:])
            if m:
                parser.advance_next_nonspace()
                parser.advance_offset(len(m.group()), False)
                parser.close_unmatched_blocks()
                container = parser.add_child('heading', parser.next_nonspace)
                # number of #s
                container.level = len(m.group().strip())
                # remove trailing ###s:
                container.string_content = re.sub(
                    r'[ \t]+#+[ \t]*$', '', re.sub(
                        r'^[ \t]*#+[ \t]*$',
                        '',
                        parser.current_line[parser.offset:]))
                parser.advance_offset(
                    len(parser.current_line) - parser.offset, False)
                return BlockStart.LEAF

        return BlockStart.NO_MATCH

    @staticmethod
    def fenced_code_block(parser, container=None):
        if not parser.indented:
            m = re.search(
                reCodeFence,
                parser.current_line[parser.next_nonspace:])
            if m:
                fence_length = len(m.group())
                parser.close_unmatched_blocks()
                container = parser.add_child(
                    'code_block', parser.next_nonspace)
                container.is_fenced = True
                container.fence_length = fence_length
                container.fence_char = m.group()[0]
                container.fence_offset = parser.indent
                parser.advance_next_nonspace()
                parser.advance_offset(fence_length, False)
                return BlockStart.LEAF

        return BlockStart.NO_MATCH

    @staticmethod
    def html_block(parser, container=None):
        if not parser.indented and \
           peek(parser.current_line, parser.next_nonspace) == '<':
            s = parser.current_line[parser.next_nonspace:]

            for block_type in range(1, 8):
                if re.search(reHtmlBlockOpen[block_type], s) and \
                   (block_type < 7 or container.t != 'paragraph'):
                    parser.close_unmatched_blocks()
                    # We don't adjust parser.offset;
                    # spaces are part of the HTML block:
                    b = parser.add_child('html_block', parser.offset)
                    b.html_block_type = block_type
                    return BlockStart.LEAF
        return BlockStart.NO_MATCH

    @staticmethod
    def setext_heading(parser, container=None):
        if not parser.indented and container.t == 'paragraph':
            m = re.search(
                reSetextHeadingLine,
                parser.current_line[parser.next_nonspace:])
            if m:
                parser.close_unmatched_blocks()
                # resolve reference link definitiosn
                while peek(container.string_content, 0) == '[':
                    pos = parser.inline_parser.parseReference(
                            container.string_content, parser.refmap)
                    if not pos:
                        break
                    container.string_content = container.string_content[pos:]
                if container.string_content:
                    heading = Node('heading', container.sourcepos)
                    heading.level = 1 if m.group()[0] == '=' else 2
                    heading.string_content = container.string_content
                    container.insert_after(heading)
                    container.unlink()
                    parser.tip = heading
                    parser.advance_offset(
                        len(parser.current_line) - parser.offset, False)
                    return BlockStart.LEAF
                else:
                    return BlockStart.NO_MATCH

        return BlockStart.NO_MATCH

    @staticmethod
    def thematic_break(parser, container=None):
        if not parser.indented and re.search(
                reThematicBreak, parser.current_line[parser.next_nonspace:]):
            parser.close_unmatched_blocks()
            parser.add_child('thematic_break', parser.next_nonspace)
            parser.advance_offset(
                len(parser.current_line) - parser.offset, False)
            return BlockStart.LEAF
        return BlockStart.NO_MATCH

    @staticmethod
    def list_item(parser, container=None):
        if (not parser.indented or container.t == 'list'):
            data = parse_list_marker(parser, container)
            if data:
                parser.close_unmatched_blocks()

                # add the list if needed
                if parser.tip.t != 'list' or \
                   not lists_match(container.list_data, data):
                    container = parser.add_child('list', parser.next_nonspace)
                    container.list_data = data

                # add the list item
                container = parser.add_child('item', parser.next_nonspace)
                container.list_data = data
                return BlockStart.CONTAINER

        return BlockStart.NO_MATCH

    @staticmethod
    def indented_code_block(parser, container=None):
        if parser.indented and \
           parser.tip.t != 'paragraph' and \
                           not parser.blank:
            # indented code
            parser.advance_offset(CODE_INDENT, True)
            parser.close_unmatched_blocks()
            parser.add_child('code_block', parser.offset)
            return BlockStart.LEAF

        return BlockStart.NO_MATCH


class Parser:
    def __init__(self, options=None):
        if options is None:
            options = {}
        self.doc = Node('document', [[1, 1], [0, 0]])
        self.block_starts = BlockStarts()
        self.tip = self.doc
        self.oldtip = self.doc
        self.current_line = ''
        self.line_number = 0
        self.offset = 0
        self.column = 0
        self.next_nonspace = 0
        self.next_nonspace_column = 0
        self.indent = 0
        self.indented = False
        self.blank = False
        self.partially_consumed_tab = False
        self.all_closed = True
        self.last_matched_container = self.doc
        self.refmap = {}
        self.last_line_length = 0
        self.inline_parser = InlineParser(options)
        self.options = options

    def add_line(self):
        """ Add a line to the block at the tip.  We assume the tip
        can accept lines -- that check should be done before calling this."""
        if self.partially_consumed_tab:
            # Skip over tab
            self.offset += 1
            # Add space characters
            chars_to_tab = 4 - (self.column % 4)
            self.tip.string_content += (' ' * chars_to_tab)
        self.tip.string_content += (self.current_line[self.offset:] + '\n')

    def add_child(self, tag, offset):
        """ Add block of type tag as a child of the tip.  If the tip can't
        accept children, close and finalize it and try its parent,
        and so on til we find a block that can accept children."""
        while not self.blocks[self.tip.t].can_contain(tag):
            self.finalize(self.tip, self.line_number - 1)

        column_number = offset + 1
        new_block = Node(tag, [[self.line_number, column_number], [0, 0]])
        new_block.string_content = ''
        self.tip.append_child(new_block)
        self.tip = new_block
        return new_block

    def close_unmatched_blocks(self):
        """Finalize and close any unmatched blocks."""
        if not self.all_closed:
            while self.oldtip != self.last_matched_container:
                parent = self.oldtip.parent
                self.finalize(self.oldtip, self.line_number - 1)
                self.oldtip = parent
            self.all_closed = True

    def find_next_nonspace(self):
        current_line = self.current_line
        i = self.offset
        cols = self.column

        try:
            c = current_line[i]
        except IndexError:
            c = ''
        while c != '':
            if c == ' ':
                i += 1
                cols += 1
            elif c == '\t':
                i += 1
                cols += (4 - (cols % 4))
            else:
                break

            try:
                c = current_line[i]
            except IndexError:
                c = ''

        self.blank = (c == '\n' or c == '\r' or c == '')
        self.next_nonspace = i
        self.next_nonspace_column = cols
        self.indent = self.next_nonspace_column - self.column
        self.indented = self.indent >= CODE_INDENT

    def advance_next_nonspace(self):
        self.offset = self.next_nonspace
        self.column = self.next_nonspace_column
        self.partially_consumed_tab = False

    def advance_offset(self, count, columns):
        current_line = self.current_line
        try:
            c = current_line[self.offset]
        except IndexError:
            c = None
        while count > 0 and c is not None:
            if c == '\t':
                chars_to_tab = 4 - (self.column % 4)
                if columns:
                    self.partially_consumed_tab = chars_to_tab > count
                    chars_to_advance = min(count, chars_to_tab)
                    self.column += chars_to_advance
                    self.offset += 0 if self.partially_consumed_tab else 1
                    count -= chars_to_advance
                else:
                    self.partially_consumed_tab = False
                    self.column += chars_to_tab
                    self.offset += 1
                    count -= 1
            else:
                self.partially_consumed_tab = False
                self.offset += 1
                # assume ascii; block starts are ascii
                self.column += 1
                count -= 1
            try:
                c = current_line[self.offset]
            except IndexError:
                c = None

    def incorporate_line(self, ln):
        """Analyze a line of text and update the document appropriately.

        We parse markdown text by calling this on each line of input,
        then finalizing the document.
        """
        self._start_line(ln)
        container = self._match_open_containers()
        if container is not None:
            container = self._open_new_blocks(container)
            self._add_line_to_container(container)
        self.last_line_length = len(self.current_line)

    def _start_line(self, ln):
        """Reset the per-line state and store the line being parsed."""
        self.oldtip = self.tip
        self.offset = 0
        self.column = 0
        self.blank = False
        self.partially_consumed_tab = False
        self.line_number += 1
        # replace NUL characters for security
        self.current_line = ln.replace('\0', '\uFFFD')

    def _match_open_containers(self):
        """Step 1: try to continue each open block, from the root down.

        Returns the last block that matched, or None when the line was
        fully consumed (a closing code fence).
        """
        container = self.doc
        while container.last_child and container.last_child.is_open:
            container = container.last_child
            self.find_next_nonspace()
            result = self.blocks[container.t].continue_(self, container)
            if result == BlockContinue.LINE_CONSUMED:
                return None
            if result == BlockContinue.NOT_MATCHED:
                container = container.parent
                break
            if result != BlockContinue.MATCHED:
                raise ValueError(
                    'continue_ must return a BlockContinue, got %r'
                    % (result,))

        self.all_closed = (container == self.oldtip)
        self.last_matched_container = container
        return container

    def _open_new_blocks(self, container):
        """Step 2: open new blocks (block quotes, lists, headings...).

        Unless the last matched container is a code block, try the block
        starts and add children to it. Returns the new innermost container.
        """
        matched_leaf = container.t != 'paragraph' and \
            self.blocks[container.t].accepts_lines
        while not matched_leaf:
            self.find_next_nonspace()

            # this is a little performance optimization:
            if not self.indented and not re.search(
                    reMaybeSpecial, self.current_line[self.next_nonspace:]):
                self.advance_next_nonspace()
                break

            result = self._try_block_starts(container)
            if result == BlockStart.NO_MATCH:
                self.advance_next_nonspace()
                break
            container = self.tip
            matched_leaf = (result == BlockStart.LEAF)
        return container

    def _try_block_starts(self, container):
        """Try each block start in order; return the first that matches."""
        for method_name in self.block_starts.METHODS:
            start = getattr(self.block_starts, method_name)
            result = start(self, container)
            if result != BlockStart.NO_MATCH:
                return result
        return BlockStart.NO_MATCH

    def _add_line_to_container(self, container):
        """Step 3: add the rest of the line to the right block."""
        if not self.all_closed and not self.blank and \
           self.tip.t == 'paragraph':
            # lazy paragraph continuation
            self.add_line()
            return

        # finalize any blocks not matched
        self.close_unmatched_blocks()
        if self.blank and container.last_child:
            container.last_child.last_line_blank = True

        self._propagate_last_line_blank(container)

        if self.blocks[container.t].accepts_lines:
            self.add_line()
            if self._closes_html_block(container):
                self.finalize(container, self.line_number)
        elif self.offset < len(self.current_line) and not self.blank:
            # create a paragraph container for one line
            self.add_child('paragraph', self.offset)
            self.advance_next_nonspace()
            self.add_line()

    def _propagate_last_line_blank(self, container):
        """Mark container and its ancestors with whether this line is blank.

        Blank lines decide whether lists are tight or loose.
        """
        last_line_blank = self.blank and \
            not self._ignores_blank_line(container)
        node = container
        while node:
            node.last_line_blank = last_line_blank
            node = node.parent

    def _ignores_blank_line(self, container):
        """Blank lines do not count for tight/loose lists in these cases.

        Block quote lines are never blank (they start with >), blanks in
        fenced code do not count, and neither does the blank line right
        after an empty list item.
        """
        t = container.t
        return (t == 'block_quote' or
                (t == 'code_block' and container.is_fenced) or
                (t == 'item' and
                 not container.first_child and
                 container.sourcepos[0][0] == self.line_number))

    def _closes_html_block(self, container):
        """True if this line ends an HTML block of types 1 to 5."""
        return (container.t == 'html_block' and
                1 <= container.html_block_type <= 5 and
                re.search(reHtmlBlockClose[container.html_block_type],
                          self.current_line[self.offset:]) is not None)

    def finalize(self, block, line_number):
        """ Finalize a block.  Close it and do any necessary postprocessing,
        e.g. creating string_content from strings, setting the 'tight'
        or 'loose' status of a list, and parsing the beginnings
        of paragraphs for reference definitions.  Reset the tip to the
        parent of the closed block."""
        above = block.parent
        block.is_open = False
        block.sourcepos[1] = [line_number, self.last_line_length]

        self.blocks[block.t].finalize(self, block)

        self.tip = above

    def process_inlines(self, block):
        """
        Walk through a block & children recursively, parsing string content
        into inline content where appropriate.
        """
        walker = block.walker()
        self.inline_parser.refmap = self.refmap
        self.inline_parser.options = self.options
        event = walker.nxt()
        while event is not None:
            node = event['node']
            t = node.t
            if not event['entering'] and (t == 'paragraph' or t == 'heading'):
                self.inline_parser.parse(node)
            event = walker.nxt()

    def parse(self, my_input):
        """ The main parsing function.  Returns a parsed document AST."""
        self.doc = Node('document', [[1, 1], [0, 0]])
        self.tip = self.doc
        self.refmap = {}
        self.line_number = 0
        self.last_line_length = 0
        self.offset = 0
        self.column = 0
        self.last_matched_container = self.doc
        self.current_line = ''
        lines = re.split(reLineEnding, my_input)
        length = len(lines)
        if len(my_input) > 0 and my_input[-1] == '\n':
            # ignore last blank line created by final newline
            length -= 1
        for i in range(length):
            self.incorporate_line(lines[i])
        while (self.tip):
            self.finalize(self.tip, length)
        self.process_inlines(self.doc)
        return self.doc


# Block behaviour for each node type.
Parser.blocks = {
    'document': Document,
    'list': List,
    'block_quote': BlockQuote,
    'item': Item,
    'heading': Heading,
    'thematic_break': ThematicBreak,
    'code_block': CodeBlock,
    'html_block': HtmlBlock,
    'paragraph': Paragraph,
}
