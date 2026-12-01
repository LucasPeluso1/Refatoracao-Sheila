import re
from collections import namedtuple
from commonmark import common
from commonmark.common import HTMLunescape, normalize_uri, unescape_string
from commonmark.node import Node
from commonmark.normalize_reference import normalize_reference

# Some regexps used in inline parser:

ESCAPED_CHAR = '\\\\' + common.ESCAPABLE

rePunctuation = re.compile(
    r'[!"#$%&\'()*+,\-./:;<=>?@\[\]\\^_`{|}~\xA1\xA7\xAB\xB6\xB7\xBB'
    r'\xBF\u037E\u0387\u055A-\u055F\u0589\u058A\u05BE\u05C0\u05C3'
    r'\u05C6\u05F3\u05F4\u0609\u060A\u060C\u060D\u061B\u061E\u061F'
    r'\u066A-\u066D\u06D4\u0700-\u070D\u07F7-\u07F9\u0830-\u083E'
    r'\u085E\u0964\u0965\u0970\u0AF0\u0DF4\u0E4F\u0E5A\u0E5B\u0F04-\u0F12'
    r'\u0F14\u0F3A-\u0F3D\u0F85\u0FD0-\u0FD4\u0FD9\u0FDA\u104A-\u104F\u10FB'
    r'\u1360-\u1368\u1400\u166D\u166E\u169B\u169C\u16EB-\u16ED\u1735\u1736'
    r'\u17D4-\u17D6\u17D8-\u17DA\u1800-\u180A\u1944\u1945\u1A1E\u1A1F\u1AA0-'
    r'\u1AA6\u1AA8-\u1AAD\u1B5A-\u1B60\u1BFC-\u1BFF\u1C3B-\u1C3F\u1C7E\u1C7F'
    r'\u1CC0-\u1CC7\u1CD3\u2010-\u2027\u2030-\u2043\u2045-\u2051\u2053-\u205E'
    r'\u207D\u207E\u208D\u208E\u2308-\u230B\u2329\u232A\u2768-\u2775\u27C5'
    r'\u27C6\u27E6-\u27EF\u2983-\u2998\u29D8-\u29DB\u29FC\u29FD\u2CF9-\u2CFC'
    r'\u2CFE\u2CFF\u2D70\u2E00-\u2E2E\u2E30-\u2E42\u3001-\u3003\u3008-\u3011'
    r'\u3014-\u301F\u3030\u303D\u30A0\u30FB\uA4FE\uA4FF\uA60D-\uA60F\uA673'
    r'\uA67E\uA6F2-\uA6F7\uA874-\uA877\uA8CE\uA8CF\uA8F8-\uA8FA\uA8FC\uA92E'
    r'\uA92F\uA95F\uA9C1-\uA9CD\uA9DE\uA9DF\uAA5C-\uAA5F\uAADE\uAADF\uAAF0'
    r'\uAAF1\uABEB\uFD3E\uFD3F\uFE10-\uFE19\uFE30-\uFE52\uFE54-\uFE61\uFE63'
    r'\uFE68\uFE6A\uFE6B\uFF01-\uFF03\uFF05-\uFF0A\uFF0C-\uFF0F\uFF1A\uFF1B'
    r'\uFF1F\uFF20\uFF3B-\uFF3D\uFF3F\uFF5B\uFF5D\uFF5F-\uFF65]|\uD800[\uDD00-'
    r'\uDD02\uDF9F\uDFD0]|\uD801\uDD6F|\uD802[\uDC57\uDD1F\uDD3F\uDE50-\uDE58'
    r'\uDE7F\uDEF0-\uDEF6\uDF39-\uDF3F\uDF99-\uDF9C]|\uD804[\uDC47-\uDC4D'
    r'\uDCBB\uDCBC\uDCBE-\uDCC1\uDD40-\uDD43\uDD74\uDD75\uDDC5-\uDDC9\uDDCD'
    r'\uDDDB\uDDDD-\uDDDF\uDE38-\uDE3D\uDEA9]|\uD805[\uDCC6\uDDC1-\uDDD7'
    r'\uDE41-\uDE43\uDF3C-\uDF3E]|\uD809[\uDC70-\uDC74]|\uD81A[\uDE6E\uDE6F'
    r'\uDEF5\uDF37-\uDF3B\uDF44]|\uD82F\uDC9F|\uD836[\uDE87-\uDE8B]'
)

reLinkTitle = re.compile(
    '^(?:"(' + ESCAPED_CHAR + '|[^"\\x00])*"' +
    '|' +
    '\'(' + ESCAPED_CHAR + '|[^\'\\x00])*\'' +
    '|' +
    '\\((' + ESCAPED_CHAR + '|[^()\\x00])*\\))')
reLinkDestinationBraces = re.compile(r'^(?:<(?:[^<>\n\\\x00]|\\.)*>)')

reEscapable = re.compile('^' + common.ESCAPABLE)
reEntityHere = re.compile('^' + common.ENTITY, re.IGNORECASE)
reTicks = re.compile(r'`+')
reTicksHere = re.compile(r'^`+')
reEllipses = re.compile(r'\.\.\.')
reDash = re.compile(r'--+')
reEmailAutolink = re.compile(
    r"^<([a-zA-Z0-9.!#$%&'*+\/=?^_`{|}~-]+@[a-zA-Z0-9]"
    r"(?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?)*)>")
reAutolink = re.compile(
    r'^<[A-Za-z][A-Za-z0-9.+-]{1,31}:[^<>\x00-\x20]*>',
    re.IGNORECASE)
reSpnl = re.compile(r'^ *(?:\n *)?')
reWhitespaceChar = re.compile(r'^^[ \t\n\x0b\x0c\x0d]')
reWhitespace = re.compile(r'[ \t\n\x0b\x0c\x0d]+')
reUnicodeWhitespaceChar = re.compile(r'^\s')
reFinalSpace = re.compile(r' *$')
reInitialSpace = re.compile(r'^ *')
reSpaceAtEndOfLine = re.compile(r'^ *(?:\n|$)')
reLinkLabel = re.compile(r'^\[(?:[^\\\[\]]|\\.){0,1000}\]')
# Matches a string of non-special characters.
reMain = re.compile(r'^[^\n`\[\]\\!<&*_\'"]+', re.MULTILINE)


def text(s):
    node = Node('text', None)
    node.literal = s
    return node


def smart_dashes(chars):
    en_count = 0
    em_count = 0
    if len(chars) % 3 == 0:
        # If divisible by 3, use all em dashes
        em_count = len(chars) // 3
    elif len(chars) % 2 == 0:
        # If divisble by 2, use all en dashes
        en_count = len(chars) // 2
    elif len(chars) % 3 == 2:
        # if 2 extra dashes, use en dashfor last 2;
        # em dashes for rest
        en_count = 1
        em_count = (len(chars) - 2) // 3
    else:
        # Use en dashes for last 4 hyphens; em dashes for rest
        en_count = 2
        em_count = (len(chars) - 4) // 3
    return ('\u2014' * em_count) + ('\u2013' * en_count)


QUOTES = ("'", '"')

# Result of InlineParser.scanDelims: length of a delimiter run and whether
# it can open and/or close emphasis.
DelimRun = namedtuple('DelimRun', 'numdelims can_open can_close')


def is_whitespace_char(c):
    """Unicode whitespace, including the no-break space (U+00A0)."""
    return bool(re.search(reUnicodeWhitespaceChar, c)) or c == '\xa0'


def is_punctuation_char(c):
    return re.search(rePunctuation, c) is not None


def flanking(c_before, c_after):
    """Return (left_flanking, right_flanking) for a delimiter run.

    A run is left-flanking when it is not followed by whitespace, and not
    followed by punctuation unless preceded by whitespace or punctuation.
    Right-flanking is the mirror image (CommonMark spec, section 6.4).
    """
    before_space = is_whitespace_char(c_before)
    before_punct = is_punctuation_char(c_before)
    after_space = is_whitespace_char(c_after)
    after_punct = is_punctuation_char(c_after)
    left = not after_space and \
        (not after_punct or before_space or before_punct)
    right = not before_space and \
        (not before_punct or after_space or after_punct)
    return left, right


def can_open_and_close(c, c_before, c_after):
    """Return (can_open, can_close) for a run of delimiter c."""
    left, right = flanking(c_before, c_after)
    if c == '_':
        # intraword _ cannot open or close emphasis
        return (left and (not right or is_punctuation_char(c_before)),
                right and (not left or is_punctuation_char(c_after)))
    if c in QUOTES:
        return left and not right, right
    return left, right


# Opening and closing curly quotes for each straight quote.
CURLY_QUOTES = {
    "'": ('\u2018', '\u2019'),
    '"': ('\u201C', '\u201D'),
}


class Delimiter:
    """An entry of the delimiter stack, a doubly linked list.

    cc is the delimiter character, numdelims how many are still unused
    and origdelims how many there were originally.
    """
    __slots__ = ('cc', 'numdelims', 'origdelims', 'node', 'previous',
                 'next', 'can_open', 'can_close')

    def __init__(self, cc, numdelims, node, previous, can_open, can_close):
        self.cc = cc
        self.numdelims = numdelims
        self.origdelims = numdelims
        self.node = node
        self.previous = previous
        self.next = None
        self.can_open = can_open
        self.can_close = can_close


class Bracket:
    """An entry of the bracket stack ([ or ![ waiting for a ]).

    index is the position just after the opening bracket; bracket_after
    is set when another bracket opens after this one.
    """
    __slots__ = ('node', 'previous', 'previous_delimiter', 'index',
                 'image', 'active', 'bracket_after')

    def __init__(self, node, previous, previous_delimiter, index, image):
        self.node = node
        self.previous = previous
        self.previous_delimiter = previous_delimiter
        self.index = index
        self.image = image
        self.active = True
        self.bracket_after = False


def is_odd_match(opener, closer):
    """The "rule of 3": a run that can both open and close cannot match
    another run if their combined length is a multiple of 3, unless both
    lengths are multiples of 3 (CommonMark spec, section 6.4)."""
    return bool((closer.can_open or opener.can_close) and
                closer.origdelims % 3 != 0 and
                (opener.origdelims + closer.origdelims) % 3 == 0)


def move_siblings_between(first, last, new_parent):
    """Move the nodes strictly between first and last into new_parent.

    With last=None, move every sibling that follows first.
    """
    node = first.nxt
    while node and node != last:
        nxt = node.nxt
        node.unlink()
        new_parent.append_child(node)
        node = nxt


class InlineParser:
    """INLINE PARSER

    These are methods of an InlineParser class, defined below.
    An InlineParser keeps track of a subject (a string to be
    parsed) and a position in that subject.
    """

    def __init__(self, options=None):
        self.subject = ''
        self.brackets = None
        self.delimiters = None
        self.pos = 0
        self.refmap = {}
        self.options = options if options is not None else {}
        # Which parser handles each special character; any other
        # character starts a run of plain text (parseString).
        self.inline_parsers = {
            '\n': self.parseNewline,
            '\\': self.parseBackslash,
            '`': self.parseBackticks,
            '*': self.parseEmphasisDelim,
            '_': self.parseEmphasisDelim,
            "'": self.parseSmartQuote,
            '"': self.parseSmartQuote,
            '[': self.parseOpenBracket,
            '!': self.parseBang,
            ']': self.parseCloseBracket,
            '<': self.parseAutolinkOrHtmlTag,
            '&': self.parseEntity,
        }

    def match(self, regexString):
        """
        If regexString matches at current position in the subject, advance
        position in subject and return the match; otherwise return None.
        """
        match = re.search(regexString, self.subject[self.pos:])
        if match is None:
            return None
        else:
            self.pos += match.end()
            return match.group()

    def peek(self):
        """ Returns the character at the current subject position, or None if
        there are no more characters."""
        if self.pos < len(self.subject):
            return self.subject[self.pos]
        else:
            return None

    def spnl(self):
        """ Parse zero or more space characters, including at
        most one newline."""
        self.match(reSpnl)
        return True

    # All of the parsers below try to match something at the current position
    # in the subject.  If they succeed in matching anything, they
    # push an inline matched, advancing the subject.

    def parseBackticks(self, block):
        """ Attempt to parse backticks, adding either a backtick code span or a
        literal sequence of backticks to the 'inlines' list."""
        ticks = self.match(reTicksHere)
        if ticks is None:
            return False
        after_open_ticks = self.pos
        matched = self.match(reTicks)
        while matched is not None:
            if matched == ticks:
                node = Node('code', None)
                contents = self.subject[after_open_ticks:self.pos-len(ticks)] \
                    .replace('\n', ' ')
                if contents.lstrip(' ') and contents[0] == contents[-1] == ' ':
                    node.literal = contents[1:-1]
                else:
                    node.literal = contents
                block.append_child(node)
                return True
            matched = self.match(reTicks)
        # If we got here, we didn't match a closing backtick sequence.
        self.pos = after_open_ticks
        block.append_child(text(ticks))
        return True

    def parseBackslash(self, block):
        """
        Parse a backslash-escaped special character, adding either the
        escaped character, a hard line break (if the backslash is followed
        by a newline), or a literal backslash to the block's children.
        Assumes current character is a backslash.
        """
        subj = self.subject
        self.pos += 1

        try:
            subjchar = subj[self.pos]
        except IndexError:
            subjchar = None

        if self.peek() == '\n':
            self.pos += 1
            node = Node('linebreak', None)
            block.append_child(node)
        elif subjchar and re.search(reEscapable, subjchar):
            block.append_child(text(subjchar))
            self.pos += 1
        else:
            block.append_child(text('\\'))

        return True

    def parseAutolink(self, block):
        """Attempt to parse an autolink (URL or email in pointy brackets)."""
        m = self.match(reEmailAutolink)

        if m:
            # email
            dest = m[1:-1]
            node = Node('link', None)
            node.destination = normalize_uri('mailto:' + dest)
            node.title = ''
            node.append_child(text(dest))
            block.append_child(node)
            return True
        else:
            m = self.match(reAutolink)
            if m:
                # link
                dest = m[1:-1]
                node = Node('link', None)
                node.destination = normalize_uri(dest)
                node.title = ''
                node.append_child(text(dest))
                block.append_child(node)
                return True

        return False

    def parseHtmlTag(self, block):
        """Attempt to parse a raw HTML tag."""
        m = self.match(common.reHtmlTag)
        if m is None:
            return False
        else:
            node = Node('html_inline', None)
            node.literal = m
            block.append_child(node)
            return True

    def scanDelims(self, c):
        """
        Scan a sequence of characters == c, and return information about
        the number of delimiters and whether they are positioned such that
        they can open and/or close emphasis or strong emphasis.  A utility
        function for strong/emph parsing.
        """
        startpos = self.pos
        numdelims = self._count_delims(c)
        if numdelims == 0:
            return None

        c_before = '\n' if startpos == 0 else self.subject[startpos - 1]
        c_after = self.peek() or '\n'
        self.pos = startpos

        can_open, can_close = can_open_and_close(c, c_before, c_after)
        return DelimRun(numdelims, can_open, can_close)

    def _count_delims(self, c):
        """Advance over the run of delimiter c and return its length.

        A quote is always a run of length 1.
        """
        if c in QUOTES:
            self.pos += 1
            return 1
        numdelims = 0
        while self.peek() == c:
            numdelims += 1
            self.pos += 1
        return numdelims

    def handleDelim(self, cc, block):
        """Handle a delimiter marker for emphasis or a quote."""
        res = self.scanDelims(cc)
        if not res:
            return False
        numdelims = res.numdelims
        startpos = self.pos

        self.pos += numdelims
        if cc == "'":
            contents = '\u2019'
        elif cc == '"':
            contents = '\u201C'
        else:
            contents = self.subject[startpos:self.pos]
        node = text(contents)
        block.append_child(node)

        # Add entry to stack for this opener
        self.delimiters = Delimiter(cc, numdelims, node, self.delimiters,
                                    res.can_open, res.can_close)
        if self.delimiters.previous is not None:
            self.delimiters.previous.next = self.delimiters
        return True

    def removeDelimiter(self, delim):
        if delim.previous is not None:
            delim.previous.next = delim.next
        if delim.next is None:
            # Top of stack
            self.delimiters = delim.previous
        else:
            delim.next.previous = delim.previous

    @staticmethod
    def removeDelimitersBetween(bottom, top):
        if bottom.next != top:
            bottom.next = top
            top.previous = bottom

    def processEmphasis(self, stack_bottom):
        """Match the emphasis and quote delimiters above stack_bottom.

        Walks forward through the delimiter stack looking for closers; for
        each one, looks back for a matching opener and turns the text in
        between into an emph/strong node (or curly quotes).
        """
        openers_bottom = dict.fromkeys(('_', '*', "'", '"'), stack_bottom)
        # Kept across closers, as in commonmark.js: when no opener is
        # examined for a closer, the previous value is reused.
        odd_match = False

        closer = self._first_delimiter_above(stack_bottom)
        while closer is not None:
            if not closer.can_close:
                closer = closer.next
                continue

            opener, odd_match = self._find_opener(
                closer, stack_bottom, openers_bottom, odd_match)
            old_closer = closer
            if closer.cc in QUOTES:
                closer = self._close_quote(opener, closer)
            elif opener is None:
                closer = closer.next
            else:
                closer = self._emphasize(opener, closer)

            if opener is None and not odd_match:
                # Set lower bound for future searches for openers.
                # We don't do this with odd_match because a ** that
                # doesn't match an earlier * might turn into an opener,
                # and the * might be matched by something else.
                openers_bottom[old_closer.cc] = old_closer.previous
                if not old_closer.can_open:
                    # A closer that can't be an opener can be removed once
                    # we've seen there's no matching opener.
                    self.removeDelimiter(old_closer)

        self._remove_delimiters_above(stack_bottom)

    def _first_delimiter_above(self, stack_bottom):
        """Return the delimiter just above stack_bottom (or None)."""
        delim = self.delimiters
        while delim is not None and delim.previous != stack_bottom:
            delim = delim.previous
        return delim

    @staticmethod
    def _find_opener(closer, stack_bottom, openers_bottom, odd_match):
        """Look back from closer for a matching opener.

        Returns (opener, odd_match); opener is None if none matches.
        """
        opener = closer.previous
        while (opener is not None and opener != stack_bottom and
               opener != openers_bottom[closer.cc]):
            odd_match = is_odd_match(opener, closer)
            if opener.cc == closer.cc and opener.can_open and not odd_match:
                return opener, odd_match
            opener = opener.previous
        return None, odd_match

    def _emphasize(self, opener, closer):
        """Wrap the inlines between opener and closer in emph or strong.

        Returns the next closer to examine.
        """
        # Calculate actual number of delimiters used from closer
        if closer.numdelims >= 2 and opener.numdelims >= 2:
            use_delims = 2
        else:
            use_delims = 1

        opener_inl = opener.node
        closer_inl = closer.node

        # Remove used delimiters from stack elts and inlines
        opener.numdelims -= use_delims
        closer.numdelims -= use_delims
        opener_inl.literal = opener_inl.literal[
            :len(opener_inl.literal) - use_delims]
        closer_inl.literal = closer_inl.literal[
            :len(closer_inl.literal) - use_delims]

        emph = Node('emph' if use_delims == 1 else 'strong', None)
        move_siblings_between(opener_inl, closer_inl, emph)
        opener_inl.insert_after(emph)

        # Remove elts between opener and closer in delimiters stack
        self.removeDelimitersBetween(opener, closer)

        # If opener has 0 delims, remove it and the inline
        if opener.numdelims == 0:
            opener_inl.unlink()
            self.removeDelimiter(opener)

        if closer.numdelims == 0:
            closer_inl.unlink()
            next_closer = closer.next
            self.removeDelimiter(closer)
            return next_closer
        return closer

    @staticmethod
    def _close_quote(opener, closer):
        """Turn a quote closer (and its opener, if any) into curly quotes.

        Returns the next closer to examine.
        """
        open_mark, close_mark = CURLY_QUOTES[closer.cc]
        closer.node.literal = close_mark
        if opener is not None:
            opener.node.literal = open_mark
        return closer.next

    def _remove_delimiters_above(self, stack_bottom):
        while self.delimiters is not None and \
                self.delimiters != stack_bottom:
            self.removeDelimiter(self.delimiters)

    def parseLinkTitle(self):
        """
        Attempt to parse link title (sans quotes), returning the string
        or None if no match.
        """
        title = self.match(reLinkTitle)
        if title is None:
            return None
        else:
            # chop off quotes from title and unescape:
            return unescape_string(title[1:-1])

    def parseLinkDestination(self):
        """
        Attempt to parse link destination, returning the string or
        None if no match.
        """
        res = self.match(reLinkDestinationBraces)
        if res is not None:
            # chop off surrounding <..>:
            return normalize_uri(unescape_string(res[1:-1]))
        if self.peek() == '<':
            return None
        return self._parse_bare_destination()

    def _parse_bare_destination(self):
        """Parse a destination without <...>: no spaces or control
        characters, and parentheses only if balanced or escaped."""
        savepos = self.pos
        stop = self._skip_bare_destination()
        if self.pos == savepos and stop != ')':
            return None
        return normalize_uri(unescape_string(self.subject[savepos:self.pos]))

    def _skip_bare_destination(self):
        """Advance to the end of a bare destination.

        Returns the character that ended it (None at the end of input).
        """
        openparens = 0
        while True:
            c = self.peek()
            if c is None or re.search(reWhitespaceChar, c):
                return c
            if c == '\\' and re.search(
                    reEscapable, self.subject[self.pos + 1:self.pos + 2]):
                self.pos += 2
            elif c == '(':
                self.pos += 1
                openparens += 1
            elif c == ')':
                if openparens < 1:
                    return c
                self.pos += 1
                openparens -= 1
            else:
                self.pos += 1

    def parseLinkLabel(self):
        """
        Attempt to parse a link label, returning number of
        characters parsed.
        """
        # Note: our regex will allow something of form [..\];
        # we disallow it here rather than using lookahead in the regex:
        m = self.match(reLinkLabel)
        if m is None or len(m) > 1001:
            return 0
        else:
            return len(m)

    def parseOpenBracket(self, block):
        """
        Add open bracket to delimiter stack and add a text node to
        block's children.
        """
        startpos = self.pos
        self.pos += 1

        node = text('[')
        block.append_child(node)

        # Add entry to stack for this opener
        self.addBracket(node, startpos, False)
        return True

    def parseBang(self, block):
        """
        If next character is [, and ! delimiter to delimiter stack and
        add a text node to block's children. Otherwise just add a text
        node.
        """
        startpos = self.pos
        self.pos += 1
        if self.peek() == '[':
            self.pos += 1

            node = text('![')
            block.append_child(node)

            # Add entry to stack for this openeer
            self.addBracket(node, startpos + 1, True)
        else:
            block.append_child(text('!'))

        return True

    def parseCloseBracket(self, block):
        """
        Try to match close bracket against an opening in the delimiter
        stack. Add either a link or image, or a plain [ character,
        to block's children. If there is a matching delimiter,
        remove it from the delimiter stack.
        """
        self.pos += 1
        startpos = self.pos

        # get last [ or ![
        opener = self.brackets
        if opener is None:
            # no matched opener, just return a literal
            block.append_child(text(']'))
            return True
        if not opener.active:
            # no matched opener, just return a literal
            block.append_child(text(']'))
            # take opener off brackets stack
            self.removeBracket()
            return True

        # If we got here, opener is a potential opener
        link = self._try_inline_link() or \
            self._try_reference_link(opener, startpos)
        if link is None:
            # no match: remove this opener from stack
            self.removeBracket()
            self.pos = startpos
            block.append_child(text(']'))
            return True

        node = Node('image' if opener.image else 'link', None)
        node.destination, title = link
        node.title = title or ''
        move_siblings_between(opener.node, None, node)
        block.append_child(node)
        self.processEmphasis(opener.previous_delimiter)
        self.removeBracket()
        opener.node.unlink()

        # We remove this bracket and processEmphasis will remove
        # later delimiters.
        # Now, for a link, we also deactivate earlier link openers.
        # (no links in links)
        if not opener.image:
            self._deactivate_link_openers()
        return True

    def _try_inline_link(self):
        """Try to parse an inline link: (destination "title").

        Returns (destination, title) or None.
        """
        if self.peek() != '(':
            return None
        savepos = self.pos
        self.pos += 1
        self.spnl()
        dest = self.parseLinkDestination()
        if dest is None:
            self.pos = savepos
            return None
        self.spnl()
        title = None
        # make sure there's a space before the title
        if re.search(reWhitespaceChar, self.subject[self.pos - 1]):
            title = self.parseLinkTitle()
        self.spnl()
        if self.peek() != ')':
            # not an inline link after all: rewind, as commonmark.js does
            self.pos = savepos
            return None
        self.pos += 1
        return dest, title

    def _try_reference_link(self, opener, startpos):
        """Try to parse a full, collapsed or shortcut reference link.

        Returns (destination, title) or None.
        """
        beforelabel = self.pos
        n = self.parseLinkLabel()
        reflabel = None
        if n > 2:
            reflabel = self.subject[beforelabel:beforelabel + n]
        elif not opener.bracket_after:
            # Empty or missing second label means to use the first
            # label as the reference.  The reference must not
            # contain a bracket. If we know there's a bracket, we
            # don't even bother checking it.
            reflabel = self.subject[opener.index:startpos]
        if n == 0:
            # If shortcut reference link, rewind before spaces we skipped.
            self.pos = startpos

        if not reflabel:
            return None
        link = self.refmap.get(normalize_reference(reflabel))
        if not link:
            return None
        return link['destination'], link['title']

    def _deactivate_link_openers(self):
        """Links cannot contain links: deactivate earlier [ openers."""
        opener = self.brackets
        while opener is not None:
            if not opener.image:
                opener.active = False
            opener = opener.previous

    def addBracket(self, node, index, image):
        if self.brackets is not None:
            self.brackets.bracket_after = True
        self.brackets = Bracket(node, self.brackets, self.delimiters,
                                index, image)

    def removeBracket(self):
        self.brackets = self.brackets.previous

    def parseEntity(self, block):
        """Attempt to parse an entity."""
        m = self.match(reEntityHere)
        if m:
            block.append_child(text(HTMLunescape(m)))
            return True
        else:
            return False

    def parseString(self, block):
        """
        Parse a run of ordinary characters, or a single character with
        a special meaning in markdown, as a plain string.
        """
        m = self.match(reMain)
        if m:
            if self.options.get('smart'):
                s = re.sub(reEllipses, '\u2026', m)
                s = re.sub(reDash, lambda x: smart_dashes(x.group()), s)
                block.append_child(text(s))
            else:
                block.append_child(text(m))
            return True
        else:
            return False

    def parseNewline(self, block):
        """
        Parse a newline.  If it was preceded by two spaces, return a hard
        line break; otherwise a soft line break.
        """
        # assume we're at a \n
        self.pos += 1
        lastc = block.last_child
        if lastc and lastc.t == 'text' and lastc.literal[-1] == ' ':
            linebreak = len(lastc.literal) >= 2 and lastc.literal[-2] == ' '
            lastc.literal = re.sub(reFinalSpace, '', lastc.literal)
            if linebreak:
                node = Node('linebreak', None)
            else:
                node = Node('softbreak', None)
            block.append_child(node)
        else:
            block.append_child(Node('softbreak', None))

        # gobble leading spaces in next line
        self.match(reInitialSpace)
        return True

    def parseReference(self, s, refmap):
        """Attempt to parse a link reference definition at the start of s.

        On success, add it to refmap (unless the label is already defined)
        and return the number of characters consumed; otherwise return 0.
        """
        self.subject = s
        self.pos = 0
        definition = self._parse_reference_definition()
        if definition is None:
            self.pos = 0
            return 0
        label, dest, title = definition
        if label not in refmap:
            refmap[label] = {'destination': dest, 'title': title}
        return self.pos

    def _parse_reference_definition(self):
        """Parse [label]: destination "title" up to the end of the line.

        Returns (normalized label, destination, title) or None.
        """
        match_chars = self.parseLinkLabel()
        if match_chars in (0, 2):  # no label, or an empty one: []
            return None
        rawlabel = self.subject[:match_chars]

        if self.peek() != ':':
            return None
        self.pos += 1

        self.spnl()
        dest = self.parseLinkDestination()
        if dest is None:
            return None

        title = self._parse_reference_title()
        if title is None:
            return None

        normlabel = normalize_reference(rawlabel)
        if normlabel == '':
            # label must contain non-whitespace characters
            return None
        return normlabel, dest, title

    def _parse_reference_title(self):
        """Parse the optional title of a reference definition.

        Whatever comes last must end the line. Returns the title ('' if
        there is none) or None if the line does not end there.
        """
        beforetitle = self.pos
        self.spnl()
        title = None
        if self.pos != beforetitle:
            title = self.parseLinkTitle()
        if title is None:
            title = ''
            # rewind before spaces
            self.pos = beforetitle

        if self.match(reSpaceAtEndOfLine) is not None:
            return title
        if title == '':
            # As in commonmark.js, an empty title that does not end the
            # line makes the whole definition invalid.
            return None
        # The title is not at the line end, but this can still be a link
        # reference if we discard the title and the destination ends the
        # line (defect D1 lived here).
        self.pos = beforetitle
        if self.match(reSpaceAtEndOfLine) is None:
            return None
        return ''

    def parseEmphasisDelim(self, block):
        """Parse a run of * or _ (emphasis delimiters)."""
        return self.handleDelim(self.peek(), block)

    def parseSmartQuote(self, block):
        """Parse ' or " as a smart quote, only if the smart option is on."""
        if not self.options.get('smart'):
            return False
        return self.handleDelim(self.peek(), block)

    def parseAutolinkOrHtmlTag(self, block):
        """Parse < as the start of an autolink or of a raw HTML tag."""
        return self.parseAutolink(block) or self.parseHtmlTag(block)

    def parseInline(self, block):
        """
        Parse the next inline element in subject, advancing subject
        position.

        On success, add the result to block's children and return True.
        On failure, return False.
        """
        c = self.peek()
        if c is None:
            return False
        parse = self.inline_parsers.get(c, self.parseString)
        if not parse(block):
            self.pos += 1
            block.append_child(text(c))
        return True

    def parseInlines(self, block):
        """
        Parse string content in block into inline children,
        using refmap to resolve references.
        """
        self.subject = block.string_content.strip()
        self.pos = 0
        self.delimiters = None
        self.brackets = None
        while (self.parseInline(block)):
            pass
        self.processEmphasis(None)

    parse = parseInlines
