#!/usr/bin/env python
import argparse
import sys
import commonmark


def main():
    parser = argparse.ArgumentParser(
        description="Process Markdown according to "
        "the CommonMark specification.")
    parser.add_argument(
        'infile',
        nargs="?",
        type=argparse.FileType('r', encoding='utf-8'),
        default=sys.stdin,
        help="Input Markdown file to parse, defaults to STDIN")
    parser.add_argument(
        '-o',
        nargs="?",
        type=argparse.FileType('w', encoding='utf-8'),
        default=sys.stdout,
        help="Output HTML/JSON/AST file, defaults to STDOUT")
    parser.add_argument('-a', action="store_true", help="Print formatted AST")
    parser.add_argument('-aj', action="store_true", help="Output JSON AST")
    args = parser.parse_args()

    if args.a:
        output_format = 'ast'
    elif args.aj:
        output_format = 'json'
    else:
        output_format = 'html'
    args.o.write(commonmark.commonmark(args.infile.read(), output_format))


if __name__ == '__main__':
    main()
