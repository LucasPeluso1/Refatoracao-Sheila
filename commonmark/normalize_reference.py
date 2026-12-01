"""Normalization of link reference labels."""
import re

__all__ = ["normalize_reference"]

SPACE_RE = re.compile(r'[ \t\r\n]+')


def normalize_reference(string):
    """
    Normalize reference label: collapse internal whitespace
    to single space, remove leading/trailing whitespace, case fold.
    """
    return SPACE_RE.sub(' ', string[1:-1].strip()).casefold()
