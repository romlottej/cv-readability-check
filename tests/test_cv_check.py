"""The test CVs are made here, about a person who does not exist."""
import pytest
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from PIL import Image

from cv_check import check

GOOD = ["Jane Example", "jane@example.com", "+44 20 7946 0000", "Experience", "Video editor, 2019 to 2024, Example Films",
        "Education", "BA Media, Example University", "Skills", "Premiere Pro, After Effects, budgeting"]


def make(path, lines, pages=1, order=None, password=None):
    c = canvas.Canvas(str(path), encrypt=password)
    for _ in range(pages):
        for i in order or range(len(lines)):
            c.drawString(60, 780 - i * 40, lines[i])
        c.showPage()
    c.save()
    return path


def levels(result, word):
    return {level for level, message in result[0] if word in message}


def test_good_cv_has_no_complaints(tmp_path):
    result = check(make(tmp_path / "a.pdf", GOOD), ["premiere pro", "Budgeting"])
    assert {level for level, _ in result[0]} == {"OK"}
    assert "Example Films" in result[1]


def test_picture_of_a_cv_fails(tmp_path):
    c = canvas.Canvas(str(tmp_path / "a.pdf"))
    c.drawImage(ImageReader(Image.new("RGB", (200, 300), "white")), 0, 0)
    c.save()
    assert check(tmp_path / "a.pdf")[0] == [("FAIL", "no text at all: this is a picture of a CV (a scan or an image export)")]


def test_keywords_are_whole_words(tmp_path):
    result = check(make(tmp_path / "a.pdf", GOOD), ["budget", "Skills"])
    assert ("FAIL", "keywords missing: budget") in result[0]


def test_missing_email(tmp_path):
    assert levels(check(make(tmp_path / "a.pdf", [x for x in GOOD if "@" not in x])), "email") == {"FAIL"}


def test_spaced_letters(tmp_path):
    assert levels(check(make(tmp_path / "a.pdf", GOOD + ["P R O F I L E"])), "spaced apart") == {"WARN"}


def test_shuffled_order(tmp_path):
    order = [8, 0, 7, 1, 6, 2, 5, 3, 4]
    assert levels(check(make(tmp_path / "a.pdf", GOOD * 2, order=order + [17, 9, 16, 10, 15, 11])), "jumps") == {"WARN"}


def test_two_columns_are_fine(tmp_path):
    c = canvas.Canvas(str(tmp_path / "a.pdf"))
    for x, lines in ((60, GOOD[:5]), (330, GOOD[5:])):
        for i, line in enumerate(lines):
            c.drawString(x, 780 - i * 40, line)
    c.save()
    assert levels(check(tmp_path / "a.pdf"), "steady order") == {"OK"}


def test_too_many_pages(tmp_path):
    assert levels(check(make(tmp_path / "a.pdf", GOOD, pages=3)), "3 pages") == {"WARN"}


def test_password(tmp_path):
    assert levels(check(make(tmp_path / "a.pdf", GOOD, password="x")), "password") == {"FAIL"}


@pytest.mark.parametrize("content", [b"", b"hello", b"%PDF-1.4 broken"])
def test_not_a_pdf(tmp_path, content):
    (tmp_path / "a.pdf").write_bytes(content)
    assert levels(check(tmp_path / "a.pdf"), "cannot be read") == {"FAIL"}


def test_hungarian_headings(tmp_path):
    lines = GOOD[:3] + ["Szakmai tapasztalat", "Tanulmányok", "Készségek"]
    assert not levels(check(make(tmp_path / "a.pdf", lines)), "not recognised")


@pytest.mark.parametrize("line,found", [
    ("Work experience", True), ("SZAKMAI TAPASZTALAT", True), ("Berufserfahrung", True), ("Experience: Example Films", True),
    ("10 years experience", False), ("Experience in sales", False), ("I have a lot of experience with cameras", False), ("tapasztalat.", False)])
def test_a_section_needs_a_heading(tmp_path, line, found):
    from cv_check import SECTIONS, headings
    assert any(w in h for h in headings(line) for w in SECTIONS["experience"]) == found


def test_the_word_in_a_sentence_is_no_section(tmp_path):
    lines = [x for x in GOOD if x != "Experience"] + ["Ten years of experience in film"]
    assert levels(check(make(tmp_path / "a.pdf", lines)), "experience section") == {"WARN"}
