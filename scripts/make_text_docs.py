"""Build DOCUMENTATION.txt, a complete plain-text version of the Markdown documentation.

Run:  python scripts/make_text_docs.py
Sources, in order: README.md, docs/WALKTHROUGH.md, docs/ARCHITECTURE.md, docs/API.md, docs/SAMPLE_DATA.md
"""
from __future__ import annotations

import re
import textwrap
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = [("PART 1 - OVERVIEW (README)", "README.md"), ("PART 2 - WALKTHROUGH", "docs/WALKTHROUGH.md"),
           ("PART 3 - ARCHITECTURE", "docs/ARCHITECTURE.md"), ("PART 4 - API REFERENCE", "docs/API.md"),
           ("PART 5 - SAMPLE DOCUMENTS", "docs/SAMPLE_DATA.md")]
W = 100


def inline(s: str) -> str:
    s = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r"[Screenshot: \2]", s)
    s = re.sub(r"\[([^\]]+)\]\((#[^)]*)\)", r"\1", s)                      # in-page anchors
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: m.group(1) if m.group(1).strip("`") == m.group(2)
               else f"{m.group(1)} ({m.group(2)})", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"\1", s)
    s = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"\1", s)
    s = s.replace("`", "")
    s = s.replace("₹", "Rs ").replace("→", "->").replace("←", "<-").replace("≤", "<=").replace("≥", ">=")
    s = s.replace("≠", "!=").replace("×", "x").replace("–", "-").replace("—", "-").replace("…", "...")
    s = s.replace("’", "'").replace("“", '"').replace("”", '"').replace("·", "|").replace("½", "1/2")
    return s


def table(rows: list[str]) -> list[str]:
    cells = [[inline(c.strip()) for c in r.strip().strip("|").split("|")] for r in rows
             if not re.match(r"^\|?\s*:?-{2,}", r.strip())]
    if not cells:
        return []
    n = max(len(r) for r in cells)
    cells = [r + [""] * (n - len(r)) for r in cells]
    widths = [max(len(r[i]) for r in cells) for i in range(n)]
    if sum(widths) + 3 * (n - 1) <= W:
        out = []
        for j, r in enumerate(cells):
            out.append("   ".join(c.ljust(widths[i]) for i, c in enumerate(r)).rstrip())
            if j == 0:
                out.append("   ".join("-" * widths[i] for i in range(n)))
        return out
    # wide table: one block per row, "Header: value" lines
    head, out = cells[0], []
    for r in cells[1:]:
        first = True
        for h, c in zip(head, r):
            if not c:
                continue
            label = f"{h}: " if h else ""
            prefix = "  * " if first else "    "
            out += textwrap.wrap(label + c, W, initial_indent=prefix, subsequent_indent="      ") or [prefix]
            first = False
        out.append("")
    return out


def convert(md: str) -> list[str]:
    out: list[str] = []
    lines = md.splitlines()
    i = 0
    para: list[str] = []

    def flush():
        if para:
            out.extend(textwrap.wrap(inline(" ".join(p.strip() for p in para)), W))
            out.append("")
            para.clear()

    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            flush()
            i += 1
            while i < len(lines) and not lines[i].startswith("```"):
                out.append("    " + lines[i].replace("₹", "Rs ").replace("─", "-").replace("►", ">"))
                i += 1
            out.append("")
        elif ln.lstrip().startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(lines[i])
                i += 1
            out += table(rows) + [""]
            continue
        elif m := re.match(r"^(#{1,4})\s+(.*)", ln):
            flush()
            t = inline(m.group(2)).strip()
            lvl = len(m.group(1))
            if lvl == 1:
                out += [t.upper(), "=" * len(t), ""]
            elif lvl == 2:
                out += ["", t, "-" * len(t), ""]
            else:
                out += [t, ""]
        elif re.match(r"^\s*---+\s*$", ln):
            flush()
        elif m := re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)", ln):
            flush()
            indent, bullet, text = m.groups()
            item = [text]
            while i + 1 < len(lines) and lines[i + 1].startswith(" " * (len(indent) + 2)) and lines[i + 1].strip() \
                    and not re.match(r"^\s*([-*]|\d+\.)\s+", lines[i + 1]):
                i += 1
                item.append(lines[i].strip())
            b = "-" if bullet in "-*" else bullet
            pad = " " * (len(indent) + 2)
            out += textwrap.wrap(inline(" ".join(item)), W, initial_indent=pad + b + " ",
                                 subsequent_indent=pad + " " * (len(b) + 1))
            if i + 1 < len(lines) and not lines[i + 1].strip():
                out.append("")
        elif ln.startswith(">"):
            flush()
            q = [ln.lstrip("> ")]
            while i + 1 < len(lines) and lines[i + 1].startswith(">"):
                i += 1
                q.append(lines[i].lstrip("> "))
            out += textwrap.wrap(inline(" ".join(q)), W - 4, initial_indent="  | ", subsequent_indent="  | ") + [""]
        elif not ln.strip():
            flush()
        else:
            para.append(ln)
        i += 1
    flush()
    cleaned: list[str] = []
    for ln in out:  # collapse runs of blank lines
        if ln.strip() or (cleaned and cleaned[-1].strip()):
            cleaned.append(ln.rstrip())
    return cleaned


def main() -> None:
    head = [
        "=" * W,
        "PROCUREMENT INTELLIGENCE - COMPLETE DOCUMENTATION".center(W),
        "AI for a manufacturer's money flows: vendor bid evaluation and invoice 3-way matching".center(W),
        "Assignment for the AI Officer (Founder's Office) role, Unicel Greens Pvt. Ltd. - Kshitij Takiar".center(W),
        f"Generated {date.today():%d %B %Y} from the Markdown sources by scripts/make_text_docs.py".center(W),
        "=" * W, "", "CONTENTS", "--------",
    ]
    head += [f"  {t}    ({src})" for t, src in SOURCES] + [""]
    body: list[str] = []
    for title, src in SOURCES:
        body += ["", "#" * W, title.center(W), f"(source: {src})".center(W), "#" * W, ""]
        body += convert((ROOT / src).read_text())
    text = "\n".join(head + body).rstrip() + "\n"
    (ROOT / "DOCUMENTATION.txt").write_text(text, encoding="utf-8")
    print(f"DOCUMENTATION.txt: {len(text.splitlines())} lines, {len(text) // 1024} KB")


if __name__ == "__main__":
    main()
