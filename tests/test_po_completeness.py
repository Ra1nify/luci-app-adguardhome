#!/usr/bin/env python3
"""Check that every translatable string in the source exists in the po files."""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP = {
    # Built at runtime from a concatenation; not a complete msgid.
    '<input type="button" class="cbi-button cbi-button-apply" value="AdGuardHome Web: ',
}


def code_strings():
    for path in ROOT.rglob("*"):
        if not path.is_file() or ".git" in path.parts or "po" in path.parts:
            continue
        if path.suffix not in (".lua", ".htm", ".js"):
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(r'translate\(\s*"((?:[^"\\]|\\.)*)"', text):
            yield match.group(1).replace('\\"', '"').replace("\\n", "\n")
        if path.suffix == ".htm":
            for match in re.finditer(r"<%:(.*?)%>", text):
                yield match.group(1)
        if path.suffix == ".js":
            for match in re.finditer(r"(?<![\w.])_\('((?:[^'\\]|\\.)*)'|(?<![\w.])_\(`((?:[^`\\]|\\.)*)`", text):
                yield (match.group(1) or match.group(2)).replace("\\'", "'").replace('\\"', '"')


def po_msgids(path):
    text = path.read_text(encoding="utf-8")
    return {
        m.group(1).replace('\\"', '"').replace("\\n", "\n")
        for m in re.finditer(r'^msgid "(.*)"$', text, re.M)
    }


def main():
    ids = po_msgids(ROOT / "po/zh_Hans/AdGuardHome.po")
    missing = sorted({s for s in code_strings() if s not in ids and s not in SKIP})
    if missing:
        print("Missing translations:")
        for item in missing:
            print("  " + item)
        return 1
    print("po completeness OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
