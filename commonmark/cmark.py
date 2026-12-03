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
    # Markdown files are UTF-8: don't depend on the console/locale encoding
    # (cp1252 on Windows) when reading STDIN or writing STDOUT.
    for stream in (args.infile, args.o):
        if stream in (sys.stdin, sys.stdout):
            stream.reconfigure(encoding='utf-8')

    if args.a:
        output_format = 'ast'
    elif args.aj:
        output_format = 'json'
    else:
        output_format = 'html'
    args.o.write(commonmark.commonmark(args.infile.read(), output_format))


if __name__ == '__main__':
    main()
