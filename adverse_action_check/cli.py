import sys
from typing import List

from . import rules
from .checks import check_content, check_retention, check_specificity, check_timing
from .model import Finding, InputError, render, show
from .readers import load_rows


def read_text(path: str) -> str:
    try:
        with open(path, "rb") as fh:
            blob = fh.read(rules.MAX_BYTES + 1)
    except OSError:
        raise InputError("%s: cannot read the file" % show(path))
    if len(blob) > rules.MAX_BYTES:
        raise InputError("%s: the file is too large (limit is %d bytes)" % (show(path), rules.MAX_BYTES))
    try:
        return blob.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("%s: the file is not UTF-8 text" % show(path))


def check_text(text: str, name: str) -> List[Finding]:
    rows = load_rows(text, name)
    return check_timing(rows) + check_content(rows) + check_specificity(rows) + check_retention(rows)


def main(argv: List[str]) -> int:
    if len(argv) != 1 or argv[0] == "" or argv[0].startswith("-"):
        sys.stderr.write(rules.USAGE + chr(10))
        return 2
    try:
        text = read_text(argv[0])
        found = check_text(text, argv[0].replace(chr(92), "/").split("/")[-1])
    except InputError as exc:
        sys.stderr.write("error: %s%s" % (exc, chr(10)))
        return 2
    sys.stdout.write(render(found, rules.ID_ORDER))
    return 1 if any(f.severity == "error" for f in found) else 0


def main_cli() -> int:
    return main(sys.argv[1:])
