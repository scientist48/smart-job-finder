"""Tests for skills.py and cv_parser.py.

Run from the project folder:  python -m unittest discover -s tests -v
"""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cv_parser import (  # noqa: E402
    CVParseError, EmptyCVError, ScannedPDFError, UnreadableCVError,
    UnsupportedFileTypeError, extract_email, extract_years_experience, parse_cv)
from skills import SKILLS, extract_skills  # noqa: E402

SAMPLES = Path(__file__).parent / "sample_cvs"


class ProfileContractTests(unittest.TestCase):
    def check_contract(self, profile):
        self.assertEqual(set(profile), {"text", "skills", "years_experience", "email"})
        self.assertIsInstance(profile["text"], str)
        self.assertIsInstance(profile["skills"], list)
        for skill in profile["skills"]:
            self.assertIsInstance(skill, str)
            self.assertEqual(skill, skill.lower())
        self.assertEqual(len(profile["skills"]), len(set(profile["skills"])))
        self.assertIsInstance(profile["years_experience"], (int, float, type(None)))
        self.assertIsInstance(profile["email"], str)

    def test_pdf(self):
        p = parse_cv(SAMPLES / "cv_data_analyst.pdf")
        self.check_contract(p)
        self.assertEqual(set(p["skills"]), {"excel", "sql", "power bi", "tableau", "python"})
        self.assertEqual(p["years_experience"], 3)
        self.assertEqual(p["email"], "ayesha.khan@example.com")
        self.assertIn("Sales dashboard", p["text"])  # second page, original case

    def test_docx_header_and_table(self):
        p = parse_cv(SAMPLES / "cv_ml_engineer.docx")
        self.check_contract(p)
        self.assertEqual(p["email"], "bilal.ahmed@example.com")  # from header
        for skill in ("r", "docker", "scikit-learn", "tensorflow"):  # table/body
            self.assertIn(skill, p["skills"])
        self.assertEqual(p["years_experience"], 2)

    def test_txt_missing_experience_and_email(self):
        p = parse_cv(str(SAMPLES / "cv_fresh_graduate.txt"))
        self.check_contract(p)
        self.assertIsNone(p["years_experience"])
        self.assertEqual(p["email"], "")
        self.assertEqual(p["skills"], ["excel", "sql", "python", "machine learning"])


class SkillTests(unittest.TestCase):
    def test_excel_aliases(self):
        for text in ("MS Excel", "Microsoft Excel", "EXCEL,", "(Excel)"):
            self.assertEqual(extract_skills(text), ["excel"], text)

    def test_power_bi_aliases(self):
        for text in ("PowerBI", "Power BI", "power-bi", "Power\nBI"):
            self.assertEqual(extract_skills(text), ["power bi"], text)

    def test_sql_aliases(self):
        for text in ("SQL", "MySQL", "Postgres", "PostgreSQL", "SQL Server", "T-SQL"):
            self.assertEqual(extract_skills(text), ["sql"], text)

    def test_no_duplicates(self):
        self.assertEqual(extract_skills("python Python PYTHON, sql mysql postgres"),
                         ["sql", "python"])

    def test_no_false_positives(self):
        for text in ("excellent communicator", "I strive to excel in teams",
                     "pythonic pandasql", "Khan, R.", "R. Ahmed", "R&D department",
                     "html2canvas", "github_user@mail.com", "go to market, grade C"):
            self.assertEqual(extract_skills(text), [], text)

    def test_punctuated_names(self):
        self.assertEqual(extract_skills("Java and JavaScript"), ["java", "javascript"])
        self.assertEqual(extract_skills("C++, C#, Node.js."), ["c++", "c#", "node.js"])

    def test_r_language_in_list(self):
        for text in ("Python, R, SQL", "R/Python", "Python and R.", "SPSS | R"):
            self.assertIn("r", extract_skills(text), text)

    def test_empty(self):
        self.assertEqual(extract_skills(""), [])
        self.assertEqual(extract_skills(None), [])

    def test_dictionary_is_lowercase(self):
        for name, aliases in SKILLS.items():
            self.assertEqual(name, name.lower())
            self.assertTrue(aliases)


class EmailTests(unittest.TestCase):
    def test_found(self):
        self.assertEqual(extract_email("Mail: a.b+jobs@uni.edu.pk."), "a.b+jobs@uni.edu.pk")
        self.assertEqual(extract_email("<mailto:x_y@site.io>"), "x_y@site.io")

    def test_missing(self):
        for text in ("", "no email here", "@handle", "user@localhost"):
            self.assertEqual(extract_email(text), "", text)


class ExperienceTests(unittest.TestCase):
    def test_stated(self):
        cases = {
            "3 years": 3, "2+ yrs": 2, "5 years of experience": 5,
            "Experience: 4 years": 4, "over 6 years' experience": 6,
            "5 years of professional data analysis\nexperience": 5,
            "2.5 years experience": 2.5, "1 year 6 months of experience": 1.5,
            "3-5 years of experience": 3, "Worked as a developer for 4 years.": 4,
            "2 yrs as a data analyst": 2, "3-year experience in sales": 3,
            "1 year of experience in SQL; 4 years of experience overall": 4,
            "0 years of experience": 0,
            "Experience (3 years)": 3, "Data analyst with 2 years in BI": 2,
            "Experience: 2 yrs 3 months": 2.25,
        }
        for text, expected in cases.items():
            self.assertEqual(extract_years_experience(text), expected, text)

    def test_not_guessed(self):
        for text in ("", "Fresh graduate", "4 years degree program", "22 years old",
                     "BS (4-year program), no experience", "2019 - 2023",
                     "Experienced analyst since 2020", "Established 25 years ago",
                     "3 years of study and no experience", "99 years experience",
                     "BS Data Science\n2022 - 2026\n4 Years",
                     "BSCS\n4 years\nExperience", "Duration: 4 years\nWork Experience",
                     "Experience\nAcme Ltd, Jan 2021 - Present"):
            self.assertIsNone(extract_years_experience(text), text)


class ErrorHandlingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def make(self, name, data=b""):
        path = Path(self.tmp.name) / name
        path.write_bytes(data)
        return path

    def test_errors(self):
        cases = [
            (self.make("cv.jpg", b"abc"), UnsupportedFileTypeError),
            (self.make("cv.doc", b"abc"), UnsupportedFileTypeError),
            (self.make("empty.pdf"), EmptyCVError),
            (self.make("blank.txt", b"   \n\n "), EmptyCVError),
            (self.make("bad.pdf", b"this is not a pdf"), UnreadableCVError),
            (self.make("bad.docx", b"this is not a docx"), UnreadableCVError),
            (self.make("binary.txt", b"\x00\x01\x02"), UnreadableCVError),
            (Path(self.tmp.name) / "missing.pdf", UnreadableCVError),
            (SAMPLES / "cv_scanned.pdf", ScannedPDFError),
        ]
        for path, error in cases:
            with self.subTest(file=path.name):
                with self.assertRaises(error) as ctx:
                    parse_cv(path)
                self.assertIsInstance(ctx.exception, CVParseError)

    def test_scanned_message_mentions_ocr(self):
        with self.assertRaisesRegex(CVParseError, "OCR is not supported"):
            parse_cv(SAMPLES / "cv_scanned.pdf")

    def test_password_protected_pdf(self):
        from pypdf import PdfReader, PdfWriter
        writer = PdfWriter()
        for page in PdfReader(str(SAMPLES / "cv_data_analyst.pdf")).pages:
            writer.add_page(page)
        writer.encrypt("secret", algorithm="RC4-128")
        path = Path(self.tmp.name) / "locked.pdf"
        with open(path, "wb") as handle:
            writer.write(handle)
        with self.assertRaisesRegex(UnreadableCVError, "password"):
            parse_cv(path)

    def test_text_encodings(self):
        for i, encoding in enumerate(("utf-8-sig", "utf-16", "cp1252")):
            path = self.make(f"{i}.txt", "Résumé – Python, 2+ yrs".encode(encoding))
            profile = parse_cv(path)
            self.assertTrue(profile["text"].startswith("Résumé"), encoding)
            self.assertEqual(profile["years_experience"], 2)


if __name__ == "__main__":
    unittest.main()
