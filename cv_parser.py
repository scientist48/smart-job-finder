"""CV parsing (Smart Job Finder - CV module).

Public function:
    parse_cv(file_path) -> {"text": str, "skills": list[str],
                            "years_experience": int | float | None,
                            "email": str}

Any problem with the file raises CVParseError (a ValueError) with a message
that can be shown to the user directly.

Command line:
    python cv_parser.py path/to/cv.pdf
"""

from __future__ import annotations

import codecs
import json
import re
import sys
import unicodedata
from pathlib import Path

from skills import extract_skills

SUPPORTED_EXTENSIONS = (".pdf", ".docx", ".txt")
# A PDF with images and fewer letters/digits than this is treated as a scan
# (scanner apps often add a tiny text watermark).
MIN_PDF_TEXT_CHARS = 40
MAX_PLAUSIBLE_YEARS = 50


# ---------------------------------------------------------------- errors
class CVParseError(ValueError):
    """Base class for every CV reading problem."""


class UnsupportedFileTypeError(CVParseError):
    pass


class EmptyCVError(CVParseError):
    pass


class UnreadableCVError(CVParseError):
    pass


class ScannedPDFError(CVParseError):
    pass


# ---------------------------------------------------------------- readers
def _pdf_resources_have_image(resources, depth: int = 0) -> bool:
    if resources is None or depth > 3:
        return False
    xobjects = resources.get_object().get("/XObject")
    if xobjects is None:
        return False
    for ref in xobjects.get_object().values():
        obj = ref.get_object()
        if obj.get("/Subtype") == "/Image":
            return True
        if obj.get("/Subtype") == "/Form" and _pdf_resources_have_image(
                obj.get("/Resources"), depth + 1):
            return True
    return False


def read_pdf(path: Path) -> str:
    """Extract text page by page. Scanned PDFs are not supported (no OCR)."""
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise CVParseError("pypdf is not installed: pip install pypdf") from exc

    try:
        reader = PdfReader(str(path))
        if reader.is_encrypted and not reader.decrypt(""):
            raise UnreadableCVError(
                "This PDF is password-protected. Remove the password and try again.")
        pages = list(reader.pages)
        text = "\n".join((page.extract_text() or "") for page in pages).strip()
    except CVParseError:
        raise
    except Exception as exc:  # pypdf raises many types on damaged files
        raise UnreadableCVError(
            f"Could not read this PDF. It may be corrupt or protected. ({exc})") from exc

    if sum(ch.isalnum() for ch in text) < MIN_PDF_TEXT_CHARS:
        try:
            has_image = any(_pdf_resources_have_image(p.get("/Resources")) for p in pages)
        except Exception:
            has_image = False
        if has_image or not text:
            raise ScannedPDFError(
                "No readable text found. This looks like a scanned or image-only PDF. "
                "OCR is not supported: upload a text-based PDF, DOCX or TXT file.")
    return text


def read_docx(path: Path) -> str:
    """Extract text paragraph by paragraph, including tables, text boxes,
    headers and footers (CV templates often put contact details there)."""
    try:
        from docx import Document
        from docx.oxml.ns import qn
        from docx.text.paragraph import Paragraph
    except ImportError as exc:
        raise CVParseError("python-docx is not installed: pip install python-docx") from exc

    fallback_tag = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"

    def paragraphs(element, parent):
        for p in element.iter(qn("w:p")):
            # Word stores each text box twice; skip the fallback copy.
            if not any(a.tag == fallback_tag for a in p.iterancestors()):
                yield Paragraph(p, parent).text

    try:
        document = Document(str(path))
        headers, footers = [], []
        for section in document.sections:
            for bucket, part in ((headers, section.header),
                                 (headers, section.first_page_header),
                                 (footers, section.footer),
                                 (footers, section.first_page_footer)):
                if not part.is_linked_to_previous:
                    bucket.extend(paragraphs(part._element, part))
        body = list(paragraphs(document.element.body, document))
    except Exception as exc:
        raise UnreadableCVError(
            f"Could not read this Word file. It may be corrupt, password-protected "
            f"or not a real .docx. ({exc})") from exc

    return "\n".join(t for t in headers + body + footers if t.strip())


def read_txt(path: Path) -> str:
    """Read a text file: UTF-8/UTF-16 (with or without BOM), else Windows-1252."""
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise UnreadableCVError(f"Could not open the file. ({exc})") from exc

    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return data.decode("utf-16", errors="replace")
    if b"\x00" in data:
        raise UnreadableCVError("This .txt file contains binary data, not plain text.")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def extract_text(file_path: str | Path) -> str:
    """Check the file and return its original (not lowercased) text."""
    path = Path(file_path)
    suffix = path.suffix.lower()
    if not path.is_file():
        raise UnreadableCVError(f"File not found: {path}")
    if suffix not in SUPPORTED_EXTENSIONS:
        hint = " Save old .doc files as .docx." if suffix == ".doc" else ""
        raise UnsupportedFileTypeError(
            f"Unsupported file type '{suffix or path.name}'. Use PDF, DOCX or TXT.{hint}")
    if path.stat().st_size == 0:
        raise EmptyCVError("The file is empty.")

    reader = {".pdf": read_pdf, ".docx": read_docx, ".txt": read_txt}[suffix]
    text = reader(path).replace("\x00", "")
    # Drop broken surrogate characters so the text can always be saved as UTF-8.
    text = text.encode("utf-8", errors="ignore").decode("utf-8").strip()
    if not text:
        raise EmptyCVError("No text was found in the file.")
    return text


# ---------------------------------------------------------------- email
_EMAIL = re.compile(
    r"(?<![\w.+-])[A-Za-z0-9_][A-Za-z0-9._%+-]*@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}")


def extract_email(text: str) -> str:
    """Return the first email address in the text, or "" if there is none."""
    match = _EMAIL.search(text or "")
    return match.group(0) if match else ""


# ---------------------------------------------------------------- experience
_NUM = r"(?<![\w.,/])(?P<num>\d{1,2}(?:\.\d)?)"
# "3", "2+", "3-5" (lower bound is used), followed by years / yrs
_YEARS = (_NUM + r"(?P<plus> ?\+)?(?: ?(?:-|to) ?\d{1,2}(?:\.\d)? ?\+?)?"
          r"[ -]?(?:years?|yrs?)\b\.?"
          r"(?:,? (?:and )?(?P<months>\d{1,2}) ?months?\b)?")
_EXP = r"(?:experience|exp\b\.?)"
_ROLE = (r"(?:analyst|developer|engineer|scientist|intern|manager|consultant|"
         r"designer|accountant|teacher|lecturer|programmer|administrator)")
# Words between "years" and "experience" that change the meaning.
_BAD_GAP = r"(?!(?:no|not|without|stud\w*|degree|education|but)\b)"

_EXPERIENCE_PATTERNS = [re.compile(p, re.MULTILINE) for p in (
    # "5 years of professional data experience" (may wrap onto the next line)
    _YEARS + r"['’]?\s(?:of\s)?(?:" + _BAD_GAP + r"[a-z&/-]+\s){0,4}?" + _EXP,
    # "Experience: 3 years", "work experience of over 4 years"
    _EXP + r" ?(?:[:|=(-] ?)?(?:(?:of|is) )?(?:(?:over|more than|about|around|"
           r"approximately|nearly) )?" + _YEARS,
    # "worked as an analyst for 3 years"
    r"\bwork(?:ed|ing)\b[^.\n]{0,50}?\bfor (?:over |more than |about )?" + _YEARS,
    # "3 years working with ...", "2 yrs as a data analyst"
    _YEARS + r" (?:of )?(?:working\b|work\b|as (?:an? )?(?:[a-z]+ ){0,2}?" + _ROLE + r"\b)",
    # "Data analyst with 2 years in ..."
    r"\b" + _ROLE + r" with (?:over |more than |about )?" + _YEARS,
)]
# A line that is only the value ("2+ yrs") is checked separately, because
# next to education lines it is usually the length of a degree.
_VALUE_ONLY_LINE = re.compile(r"^[ \W]*?" + _YEARS + r" ?[.;]?$", re.MULTILINE)
_EDUCATION = re.compile(
    r"\b(?:education|degree|bachelor|master|bs(?:c|cs|ds|se|it)?|ms(?:c|cs)?|university|college|"
    r"school|semester|diploma|program|programme)\b")
_PLUS_PATTERN = re.compile(_YEARS)  # "2+ yrs" anywhere

_NOT_EXPERIENCE_AFTER = re.compile(
    r"^['’]?[ -]?(?:old\b|of age\b|(?:\w+ )?(?:degree|program|programme|course|diploma|"
    r"bachelor|bsc?\b|study|studies))")


def extract_years_experience(text: str) -> int | float | None:
    """Return the largest clearly stated number of years of experience.

    Returns None when nothing reliable is found. Employment dates such as
    "2020 - 2023" are NOT added up, because that would be a guess.
    """
    clean = unicodedata.normalize("NFKC", text or "").lower()
    clean = re.sub(r"[\u2010-\u2015\u2212]", "-", clean)
    clean = re.sub(r"[^\S\n]+", " ", clean)          # keep line breaks
    clean = "\n".join(line.strip() for line in clean.split("\n"))

    matches = [m for p in _EXPERIENCE_PATTERNS for m in p.finditer(clean)]
    # Wrapped onto a new line: only trust "N years of ...\nexperience", so that
    # "4 years" followed by an "Experience" heading is not counted.
    matches = [m for m in matches
               if "\n" not in m.group(0) or re.search(r"(?:years?|yrs?)['’]?\sof\s", m.group(0))]
    matches += [m for m in _PLUS_PATTERN.finditer(clean) if m.group("plus")]
    for m in _VALUE_ONLY_LINE.finditer(clean):
        before = clean[:m.start()].split("\n")[-3:]
        after = clean[m.end():].split("\n")[:3]
        following = next((line for line in after if line), "")
        # A heading right after the value starts a new section.
        next_is_heading = re.fullmatch(r"(?:work |professional )?experience ?:?", following)
        if not next_is_heading and not _EDUCATION.search(" ".join(before + after)):
            matches.append(m)

    values = []
    for m in matches:
        unit_end = m.end("months") if m.group("months") else m.end("num")
        tail = re.sub(r"^ ?\+?[ -]?(?:years?|yrs?)", "", clean[unit_end:unit_end + 40])
        if _NOT_EXPERIENCE_AFTER.match(tail):
            continue
        years = float(m.group("num"))
        months = int(m.group("months") or 0)
        if months < 12:
            years += months / 12
        if years <= MAX_PLAUSIBLE_YEARS:
            values.append(years)

    if not values:
        return None
    best = round(max(values), 2)
    return int(best) if best.is_integer() else best


# ---------------------------------------------------------------- main API
def parse_cv(file_path: str | Path) -> dict:
    """Read a PDF, DOCX or TXT CV and return the candidate profile."""
    text = extract_text(file_path)
    return {
        "text": text,
        "skills": extract_skills(text),
        "years_experience": extract_years_experience(text),
        "email": extract_email(text),
    }


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: python cv_parser.py <cv.pdf | cv.docx | cv.txt>")
        return 2
    try:
        profile = parse_cv(argv[1])
    except CVParseError as exc:
        print(f"Error: {exc}")
        return 1
    if hasattr(sys.stdout, "reconfigure"):  # Windows consoles
        sys.stdout.reconfigure(errors="replace")
    print(json.dumps(profile, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
