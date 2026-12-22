#!/usr/bin/env python3
"""Read a CV the way screening software does, and say what could go wrong.

    python3 cv_check.py my_cv.pdf
    python3 cv_check.py my_cv.pdf --keywords "video editing, Premiere Pro, budget"
    python3 cv_check.py my_cv.pdf --text what_they_see.txt

Ends with 1 if something failed, 0 otherwise. The file never leaves your computer.
"""
import argparse
import re
import sys
import unicodedata
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PyPdfError

# English, Hungarian, German. Compared without accents and capitals.
SECTIONS = {
    "experience": ("experience", "employment", "work history", "career", "tapasztalat", "munkahely", "berufserfahrung"),
    "education": ("education", "studies", "tanulmany", "vegzettseg", "kepzettseg", "ausbildung", "bildung"),
    "skills": ("skills", "competenc", "expertise", "keszseg", "kompetenci", "ismeretek", "kenntnisse", "fahigkeiten"),
}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
PHONE = re.compile(r"\+?\(?\d[\d ()/.-]{6,}\d")
SPACED = re.compile(r"(?<!\S)(?:[^\W\d_] ){4,}[^\W\d_](?!\S)")
NOT_A_HEADING = re.compile(r"\d|[.,;!?]$|\b(in|with|of|for|my|years?|eves|evek|jahre|mit)\b")
JUMPS = 4       # how often the text may jump back up a page before it looks shuffled; two columns need one or two


def plain(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.replace("\u00ad", ""))
    return " ".join("".join(c for c in text if not unicodedata.combining(c)).lower().split())


def headings(text: str) -> list[str]:
    """Lines that can be a heading: up to four words and no sentence. "Skills: Premiere, Resolve" counts as "Skills"."""
    lines = (plain(line).split(":")[0].strip(" -|*\u2022") for line in text.splitlines())
    return [line for line in lines if line and len(line.split()) <= 4 and not NOT_A_HEADING.search(line)]


def fonts(page) -> dict:
    """Name -> problem ("" if none) for the fonts a page uses."""
    found = {}
    resources = page.get("/Resources")
    table = resources.get_object().get("/Font") if resources else None
    for ref in (table.get_object().values() if table else ()):
        font = ref.get_object()
        name = str(font.get("/BaseFont", font.get("/Name", "unnamed"))).lstrip("/").split("+")[-1]
        kind = font.get("/Subtype")
        if kind == "/Type3":
            found[name] = "drawn as pictures (Type 3)"
        elif kind == "/Type0" and "/ToUnicode" not in font:
            found[name] = "without a letter table (no ToUnicode)"
        else:
            found.setdefault(name, "")
    return found


def read_page(page) -> tuple[str, int]:
    """The text in the order it is stored, and how often it jumps back up the page."""
    heights = []

    def visit(text, cm, tm, font, size):
        if text.strip():
            heights.append(tm[4] * cm[1] + tm[5] * cm[3] + cm[5])
    text = page.extract_text(visitor_text=visit)
    return text, sum(b - a > 30 for a, b in zip(heights, heights[1:]))


def check(path, keywords=(), max_pages=2) -> tuple[list, str]:
    """Returns ([(level, message)], text). Levels: FAIL, WARN, OK."""
    out = []
    say = lambda level, message: out.append((level, message))
    try:
        pdf = PdfReader(path)
        if pdf.is_encrypted and not pdf.decrypt(""):
            return [("FAIL", "the file needs a password")], ""
        pages = [read_page(p) for p in pdf.pages]
        used = [fonts(p) for p in pdf.pages]
    except (PyPdfError, OSError, ValueError, KeyError) as e:
        return [("FAIL", f"the file cannot be read as a PDF ({e})")], ""
    text = "\n".join(t for t, _ in pages)
    low = plain(text)

    empty = [n for n, (t, _) in enumerate(pages, 1) if len(t.strip()) < 20]
    if len(empty) == len(pages):
        say("FAIL", "no text at all: this is a picture of a CV (a scan or an image export)")
        return out, text
    if empty:
        say("WARN", f"no text on page {', '.join(map(str, empty))}")
    say("OK" if len(pages) <= max_pages else "WARN", f"{len(pages)} page{'s' * (len(pages) > 1)}")

    bad = sum(c == "\ufffd" or unicodedata.category(c) in ("Co", "Cn") or (ord(c) < 32 and c not in "\n\r\t") for c in text)
    if bad > max(3, len(text) * 0.01):
        say("FAIL", f"{bad} characters come out as rubbish")
    elif bad:
        say("WARN", f"{bad} characters are unreadable, probably icons")
    else:
        say("OK", "all characters are readable")

    problems = {f"{name}: {why}" for page in used for name, why in page.items() if why}
    for p in sorted(problems):
        say("WARN", f"font {p}, some programs cannot read it")
    if not problems:
        say("OK", "fonts are stored as real text")

    spaced = SPACED.findall(text)
    if spaced:
        say("WARN", f'letters are spaced apart, so words fall to pieces: "{spaced[0].strip()}"')
    shuffled = [n for n, (_, jumps) in enumerate(pages, 1) if jumps > JUMPS]
    if shuffled:
        say("WARN", f"the text jumps up and down on page {', '.join(map(str, shuffled))}: read it with --text")
    else:
        say("OK", "the text runs in a steady order")

    say(*(("OK", "email address found") if EMAIL.search(text) else ("FAIL", "no email address in the text")))
    say(*(("OK", "phone number found") if PHONE.search(text) else ("WARN", "no phone number in the text")))
    lines = headings(text)
    for name, words in SECTIONS.items():
        found = any(w in line for line in lines for w in words)
        say("OK" if found else "WARN", f"{name} section {'found' if found else 'not recognised, put a common heading on its own line'}")

    missing = [k for k in keywords if not re.search(rf"(?<!\w){re.escape(plain(k))}(?!\w)", low)]
    if missing:
        say("FAIL", f"keywords missing: {', '.join(missing)}")
    elif keywords:
        say("OK", f"all {len(keywords)} keywords found")
    return out, text


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("--keywords", default="", help="words from the job ad, separated by commas")
    ap.add_argument("--max-pages", type=int, default=2)
    ap.add_argument("--text", metavar="FILE", help="save the text the software gets")
    a = ap.parse_args()
    result, text = check(a.pdf, [k.strip() for k in a.keywords.split(",") if k.strip()], a.max_pages)
    for level, message in result:
        print(f"{level:5}{message}")
    if a.text:
        Path(a.text).write_text(text, encoding="utf-8")
    return int(any(level == "FAIL" for level, _ in result))


if __name__ == "__main__":
    sys.exit(main())
