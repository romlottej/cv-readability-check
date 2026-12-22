# cv-readability-check

Many employers let software read a CV before a person does. A CV can look perfect and still reach that software as a blank page, broken words or a shuffled text. This tool reads your PDF in a similar way and tells you what could go wrong.

    $ python3 cv_check.py my_cv.pdf --keywords "video editing, Premiere Pro, budget"
    OK   1 page
    OK   all characters are readable
    OK   fonts are stored as real text
    WARN letters are spaced apart, so words fall to pieces: "P R O F I L E"
    OK   the text runs in a steady order
    OK   email address found
    OK   phone number found
    OK   experience section found
    OK   education section found
    OK   skills section found
    FAIL keywords missing: budget

Your CV stays on your computer. Nothing is uploaded.

## Install

Python 3.10 or newer, and one package:

    pip install pypdf

## What it checks

| Check | Why |
|---|---|
| Is there any text? | Scans and image exports contain none |
| Are the characters readable? | Icon fonts and some exports turn letters into rubbish |
| Are the fonts real text? | Some programs draw letters as pictures (Type 3 fonts) |
| Are letters spaced apart? | "E X P E R I E N C E" is ten words for a program |
| Does the text run in order? | Design programs can store text boxes in any order |
| Email, phone, usual headings | Software looks for these first. It knows English, Hungarian and German headings, and they need their own line: "10 years experience" in a sentence does not count |
| Keywords | Whole words from the job ad, in any case, with or without accents |

`--text what_they_see.txt` saves the text itself. Read it once from top to bottom, because that shows more than any check.

## What it cannot tell you

Every company uses different software, and none of them publish how it works. A clean result means the file is readable. It says nothing about how you would be ranked or whether the CV is good. The order check is an estimate, and two-column layouts are fine for it as long as each column is stored in one piece.

Keywords are matched as written: "budgeting" does not count as "budget". Only add a word if it is true.

## Tests

    pip install pytest reportlab pillow
    pytest

Idea and testing: Bence Gregus. The code was written with Claude Code. MIT licence.
