# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml", "typer"]
# ///
"""Check both citation styles against the examples in the Vademecum.

Reads cases.yaml, renders every case with
  - the LaTeX style (biblatex.cfg, compiled with pdflatex + biber) and
  - the Zotero style (the .csl file, rendered with citeproc-js, like in Zotero),
and compares the result with the line the Vademecum prints.

Run from anywhere:  uv run .eval/run_eval.py [--style latex|zotero|all] [--show-passed]
"""
import json
import re
import shutil
import subprocess
import unicodedata
from dataclasses import dataclass, field
from html import unescape
from pathlib import Path

import typer
import yaml

EVAL_DIR = Path(__file__).resolve().parent
REPO_DIR = EVAL_DIR.parent
BUILD_DIR = EVAL_DIR / "build"
CSL_FILE = REPO_DIR / "universitat-heidelberg-germanistische-linguistik.csl"
CFG_FILE = REPO_DIR / "biblatex.cfg"
ODT_FILE = EVAL_DIR / "man_eval.odt"


# ---------------------------------------------------------------- test cases

@dataclass
class Entry:
    """One bibliography entry, stored the way Zotero stores it."""
    id: str
    type: str
    expected: str
    source: str = ""
    year: int | None = None
    author: list = field(default_factory=list)
    editor: list = field(default_factory=list)
    title: str = ""
    container: str = ""
    edition: str = ""
    volume: str = ""
    issue: str = ""
    pages: str = ""
    place: str = ""
    publisher: str = ""
    genre: str = ""
    url: str = ""
    accessed: str = ""

    @staticmethod
    def names(flat):
        """[Auer, Peter, Hilpert, Martin] -> [(Auer, Peter), (Hilpert, Martin)]"""
        return list(zip(flat[0::2], flat[1::2]))

    def to_csl(self):
        item = {"id": self.id, "type": self.type, "title": self.title}
        if self.year:
            item["issued"] = {"date-parts": [[self.year]]}
        for role in ("author", "editor"):
            if getattr(self, role):
                item[role] = [{"family": f, "given": g}
                              for f, g in self.names(getattr(self, role))]
        simple = {"container-title": self.container, "edition": self.edition,
                  "volume": self.volume, "issue": self.issue, "page": self.pages,
                  "publisher-place": self.place, "publisher": self.publisher,
                  "genre": self.genre, "URL": self.url}
        item.update({k: v for k, v in simple.items() if v})
        if self.accessed:
            item["accessed"] = {"date-parts": [[int(x) for x in self.accessed.split("-")]]}
        return item

    def to_bib(self):
        if self.type == "book":
            bibtype = "book" if self.author else "collection"
        else:
            bibtype = {"chapter": "incollection", "entry-encyclopedia": "incollection",
                       "article-journal": "article", "thesis": "thesis",
                       "webpage": "online"}[self.type]
        container_field = "journaltitle" if bibtype == "article" else "booktitle"
        fields = {
            "author": " and ".join(f"{f}, {g}" for f, g in self.names(self.author)),
            "editor": " and ".join(f"{f}, {g}" for f, g in self.names(self.editor)),
            "year": str(self.year or ""),
            "title": self.title,
            container_field: self.container,
            "edition": self.edition,
            "volume": self.volume,
            "number": self.issue,
            "pages": self.pages.replace("–", "--"),
            "location": self.place.replace("/", " and "),
            "type": self.genre,
            "url": self.url,
            "urldate": self.accessed,
        }
        fields["institution" if bibtype == "thesis" else "publisher"] = self.publisher
        body = ",\n".join(f"  {k} = {{{v}}}" for k, v in fields.items() if v)
        return f"@{bibtype}{{{self.id},\n{body}\n}}\n"


@dataclass
class CitationCase:
    """One citation in the running text."""
    id: str
    key: str
    expected: str
    source: str = ""
    locator: str = ""
    prefix: str = ""
    narrative: bool = False


def load_cases():
    data = yaml.safe_load((EVAL_DIR / "cases.yaml").read_text(encoding="utf-8"))
    entries = [Entry(**e) for e in data["entries"]]
    citations = [CitationCase(**c) for c in data["citations"]]
    return entries, citations


def normalize(text):
    """Ignore differences you cannot see: spacing, quote shapes, ligatures."""
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("’", "'").replace("‘", "'").replace("‒", "–")
    return re.sub(r"\s+", " ", text).strip()


# ---------------------------------------------------------------- LaTeX style

LATEX_DOC = r"""\documentclass{article}
\usepackage[paperwidth=500cm, paperheight=100cm, margin=1cm]{geometry}
\usepackage[ngerman]{babel}
\usepackage[T1]{fontenc}
\usepackage{csquotes}
\usepackage[backend=biber, style=authoryear]{biblatex}
\addbibresource{eval.bib}
\urlstyle{same}
% Mark italics as *...* so they survive the conversion to plain text
% (inside the bibliography biblatex uses its internal copy \blx@imc@mkbibemph)
\makeatletter
\protected\long\def\blx@imc@mkbibemph#1{*#1*}
\makeatother
\setlength{\parindent}{0pt}
\begin{document}
\hyphenpenalty=10000 \exhyphenpenalty=10000
%CITATIONS%
\nocite{*}
\printbibliography[heading=none]
\end{document}
"""


def render_latex(entries, citations):
    """Return ({citation id: text}, [bibliography lines])."""
    out = BUILD_DIR / "latex"
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copy(CFG_FILE, out / "biblatex.cfg")
    (out / "eval.bib").write_text("".join(e.to_bib() for e in entries), encoding="utf-8")

    lines = []
    for number, c in enumerate(citations):
        command = r"\textcite" if c.narrative else r"\parencite"
        prefix = f"[{c.prefix}]" if c.prefix else ""
        locator = f"[{c.locator}]" if c.locator or c.prefix else ""
        # A number, not the id: LaTeX cannot print "_" in plain text
        lines.append(f"CITE-{number}: {command}{prefix}{locator}{{{c.key}}}\\par")
    (out / "eval.tex").write_text(
        LATEX_DOC.replace("%CITATIONS%", "\n".join(lines)), encoding="utf-8")

    for cmd in (["pdflatex"], ["biber"], ["pdflatex"], ["pdflatex"]):
        args = cmd + (["-interaction=nonstopmode"] if cmd[0] == "pdflatex" else []) + ["eval"]
        result = subprocess.run(args, cwd=out, capture_output=True)
        if cmd[0] == "biber" and result.returncode != 0:
            raise RuntimeError(f"biber failed, see {out / 'eval.blg'}")
    if not (out / "eval.pdf").exists():
        raise RuntimeError(f"pdflatex failed, see {out / 'eval.log'}")

    text = subprocess.run(["pdftotext", "-nopgbrk", "eval.pdf", "-"], cwd=out,
                          capture_output=True, text=True, check=True).stdout
    cites, bib_lines = {}, []
    for line in text.splitlines():
        if not line.strip():
            continue
        match = re.match(r"CITE-(\d+): (.*)", line)
        if match:
            cites[citations[int(match.group(1))].id] = match.group(2)
        else:
            bib_lines.append(line)
    return cites, bib_lines


# ---------------------------------------------------------------- Zotero style

def render_zotero(entries, citations):
    """Return ({citation id: text}, [bibliography lines]).

    Uses citeproc-js (render_zotero.js), the same citation processor as Zotero.
    """
    if not (EVAL_DIR / "node_modules" / "citeproc").exists():
        raise RuntimeError("citeproc-js is missing. Install it once with: npm install --prefix .eval")
    cases = [c for c in citations if not c.narrative]
    request = {
        "style": str(CSL_FILE),
        "items": [e.to_csl() for e in entries],
        "citations": [{"id": c.id, "key": c.key, "locator": c.locator, "prefix": c.prefix}
                      for c in cases],
    }
    result = subprocess.run(["node", str(EVAL_DIR / "render_zotero.js")],
                            input=json.dumps(request), capture_output=True,
                            text=True, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError(f"render_zotero.js failed:\n{result.stderr}")
    output = json.loads(result.stdout)

    def as_text(html):
        html = re.sub(r"</?i>", "*", html)
        return unescape(re.sub(r"<[^>]+>", "", html))

    cites = {key: as_text(value) for key, value in output["cites"].items()}
    return cites, [as_text(line) for line in output["bibliography"]]


# ---------------------------------------------------------------- word processor

ODT_NS = {"text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
          "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
          "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"}


def render_odt(entries, citations):
    """Return ({}, [bibliography lines]) from man_eval.odt.

    man_eval.odt is made by hand: the "Citation-Eval" collection inserted as a
    bibliography with the Zotero plugin in LibreOffice. It holds no citations.
    """
    import xml.etree.ElementTree as ET
    import zipfile

    with zipfile.ZipFile(ODT_FILE) as odt:
        root = ET.fromstring(odt.read("content.xml"))
    q = lambda prefix, name: f"{{{ODT_NS[prefix]}}}{name}"

    italic = set()
    for s in root.iter(q("style", "style")):
        props = s.find("style:text-properties", ODT_NS)
        if props is not None and props.get(q("fo", "font-style")) == "italic":
            italic.add(s.get(q("style", "name")))

    def text_of(element):
        """Text of an element, italics as *...*."""
        parts = [element.text or ""]
        for child in element:
            if child.tag == q("text", "s"):
                parts.append(" " * int(child.get(q("text", "c"), "1")))
            elif child.tag == q("text", "tab"):
                parts.append(" ")
            else:
                inner = text_of(child)
                if child.get(q("text", "style-name")) in italic and inner.strip():
                    inner = f"*{inner}*"
                parts.append(inner)
            parts.append(child.tail or "")
        return "".join(parts)

    lines = [text_of(p) for p in root.iter(q("text", "p"))]
    return {}, [line for line in lines if line.strip()]


# ---------------------------------------------------------------- comparison

def closest(expected, candidates):
    """The output line that starts most like the expected line."""
    def shared_start(a, b):
        n = 0
        while n < min(len(a), len(b)) and a[n] == b[n]:
            n += 1
        return n
    return max(candidates, key=lambda c: shared_start(expected, c), default="")


def evaluate(name, render, entries, citations, show_passed):
    cites, bib_lines = render(entries, citations)
    bib_lines = [normalize(line) for line in bib_lines]
    failed = 0
    total = 0

    print(f"\n=== {name} ===")
    for e in entries:
        total += 1
        want = normalize(e.expected)
        ok = want in bib_lines
        failed += not ok
        if not ok or show_passed:
            print(f"{'PASS' if ok else 'FAIL'}  {e.id}  ({e.source})")
        if not ok:
            print(f"   want: {want}")
            print(f"   got:  {closest(want, bib_lines)}")
    for c in citations:
        if c.narrative and render is render_zotero:
            continue  # the Zotero style has no narrative citation
        if render is render_odt:
            continue  # the document holds no citations
        total += 1
        want, got = normalize(c.expected), normalize(cites.get(c.id, "(no output)"))
        ok = want == got
        failed += not ok
        if not ok or show_passed:
            print(f"{'PASS' if ok else 'FAIL'}  cite:{c.id}  ({c.source})")
        if not ok:
            print(f"   want: {want}")
            print(f"   got:  {got}")
    print(f"{total - failed}/{total} passed")
    return failed


def main(style: str = typer.Option("all", help="latex, zotero, odt or all"),
         show_passed: bool = typer.Option(False, help="Also list the passed cases")):
    entries, citations = load_cases()
    renderers = {"latex": ("LaTeX (biblatex.cfg)", render_latex),
                 "zotero": ("Zotero (.csl)", render_zotero),
                 "odt": ("Word processor (man_eval.odt)", render_odt)}
    chosen = renderers if style == "all" else {style: renderers[style]}
    failed = sum(evaluate(name, render, entries, citations, show_passed)
                 for name, render in chosen.values())
    raise typer.Exit(code=1 if failed else 0)


if __name__ == "__main__":
    typer.run(main)
