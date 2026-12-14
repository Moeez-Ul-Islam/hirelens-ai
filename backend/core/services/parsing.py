"""Resume parsing: PDF (pypdf), DOCX (python-docx, zip/xml fallback).

Extraction is deterministic and evidence-based: every extracted skill
carries the line it was found on. If a PDF yields too little text it is
marked needs_ocr rather than faking content.
"""
import io
import re
import zipfile
import time
import xml.etree.ElementTree as ET

from django.conf import settings

from .skills import SKILL_GROUPS

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,4}\)?[\s.-]?){2}\d{3,4}")
EXPERIENCE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b", re.IGNORECASE)
EDUCATION_KEYWORDS = [
    "bachelor", "master", "phd", "doctorate", "bs ", "b.s", "ms ", "m.s", "bsc", "msc",
    "bba", "mba", "degree", "university", "college", "diploma", "intermediate", "matric",
]
MIN_TEXT_CHARS = 50


def validate_resume_bytes(filename, data, max_bytes):
    """Return error string or None. Checks size, extension and magic bytes."""
    if len(data) == 0:
        return "File is empty."
    if len(data) > max_bytes:
        return f"File exceeds {max_bytes // (1024 * 1024)}MB limit."
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        if not data.startswith(b"%PDF"):
            return "File extension is .pdf but content is not a PDF."
    elif name.endswith(".docx"):
        if not data.startswith(b"PK\x03\x04"):
            return "File extension is .docx but content is not a DOCX (zip) file."
    else:
        return "Only PDF and DOCX resumes are supported."
    return None


def extract_text(filename, data):
    """Return (text, parse_status, error)."""
    name = (filename or "").lower()
    try:
        if name.endswith(".pdf"):
            text = _extract_pdf(data)
        elif name.endswith(".docx"):
            text = _extract_docx(data)
        else:
            return "", "failed", "Unsupported file type."
    except Exception as exc:  # corrupt file etc.
        return "", "failed", f"{type(exc).__name__}: {exc}"
    text = (text or "").strip()
    max_chars = int(getattr(settings, "MAX_EXTRACTED_TEXT_CHARS", 200000) or 200000)
    truncated = len(text) > max_chars
    if truncated:
        text = text[:max_chars]
    if len(text) < MIN_TEXT_CHARS:
        return text, "needs_ocr", (
            "Extracted text is too short; this file likely needs OCR. "
            "No OCR was run and no content was invented."
        )
    return text, "parsed", "Extracted text was truncated at the safety limit." if truncated else ""


def _extract_pdf(data):
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if len(reader.pages) > int(getattr(settings, "MAX_PDF_PAGES", 50) or 50):
        raise ValueError("PDF exceeds the maximum page limit.")
    pages = []
    started = time.monotonic()
    for page in reader.pages:
        if time.monotonic() - started > 15:
            raise ValueError("PDF parsing timed out.")
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            pages.append("")
    return "\n".join(pages)


def _validate_docx_archive(data):
    max_entries = int(getattr(settings, "MAX_DOCX_ENTRIES", 200) or 200)
    max_uncompressed = int(getattr(settings, "MAX_DOCX_UNCOMPRESSED_BYTES", 50*1024*1024) or 50*1024*1024)
    max_xml = int(getattr(settings, "MAX_DOCX_XML_BYTES", 20*1024*1024) or 20*1024*1024)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        infos = zf.infolist()
        if len(infos) > max_entries:
            raise ValueError("DOCX contains too many entries.")
        total = sum(info.file_size for info in infos)
        compressed = sum(info.compress_size for info in infos) or 1
        if total > max_uncompressed or total / compressed > 100:
            raise ValueError("DOCX decompressed size exceeds the safety limit.")
        for info in infos:
            if info.filename == "word/document.xml" and info.file_size > max_xml:
                raise ValueError("DOCX document XML exceeds the safety limit.")


def _extract_docx(data):
    _validate_docx_archive(data)
    try:
        import docx

        document = docx.Document(io.BytesIO(data))
        lines = [p.text[:5000] for p in document.paragraphs[:5000]]
        for table in document.tables[:100]:
            for row in table.rows[:500]:
                lines.append(" | ".join(cell.text[:1000] for cell in row.cells[:50]))
        return "\n".join(lines)
    except ImportError:
        return _extract_docx_zip_fallback(data)


def _extract_docx_zip_fallback(data):
    _validate_docx_archive(data)
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        info = zf.getinfo("word/document.xml")
        with zf.open(info) as stream:
            xml_bytes = stream.read(int(getattr(settings, "MAX_DOCX_XML_BYTES", 20*1024*1024) or 20*1024*1024) + 1)
        if len(xml_bytes) > int(getattr(settings, "MAX_DOCX_XML_BYTES", 20*1024*1024) or 20*1024*1024):
            raise ValueError("DOCX document XML exceeds the safety limit.")
    root = ET.fromstring(xml_bytes)
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    lines = []
    for para in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"):
        texts = [node.text or "" for node in para.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")]
        if texts:
            lines.append("".join(texts))
    return "\n".join(lines)


def _lines(text):
    return [ln.strip() for ln in (text or "").splitlines() if ln.strip()]


def _skill_pattern(term):
    # Word-ish boundaries that still allow c++, c#, .net, node.js, ci/cd
    return re.compile(r"(?<![A-Za-z0-9])" + re.escape(term) + r"(?![A-Za-z0-9])", re.IGNORECASE)


def extract_profile(text):
    """Deterministic profile extraction with evidence snippets."""
    lines = _lines(text)
    lowered = (text or "").lower()

    email_match = EMAIL_RE.search(text or "")
    phone = ""
    for match in PHONE_RE.finditer(text or ""):
        digits = re.sub(r"\D", "", match.group(0))
        if 10 <= len(digits) <= 15:
            phone = match.group(0).strip()
            break

    skills, skill_evidence = [], {}
    for canonical, group in SKILL_GROUPS.items():
        for term in [canonical] + group["aliases"]:
            if _skill_pattern(term).search(lowered):
                skills.append(canonical)
                for line in lines:
                    if _skill_pattern(term).search(line.lower()):
                        skill_evidence[canonical] = line[:300]
                        break
                break

    years = [float(m.group(1)) for m in EXPERIENCE_RE.finditer(text or "")]
    experience_years = min(max(years), 60) if years else 0
    experience_evidence = ""
    if years:
        for line in lines:
            if EXPERIENCE_RE.search(line):
                experience_evidence = line[:300]
                break

    education = [ln[:300] for ln in lines if any(k in ln.lower() for k in EDUCATION_KEYWORDS)][:5]

    projects, in_projects = [], False
    for line in lines:
        low = line.lower()
        if re.match(r"^(projects?|portfolio|selected work)\s*:?\s*$", low):
            in_projects = True
            continue
        if in_projects and re.match(r"^(experience|education|skills|summary|certifications?|languages?|references?)\b", low):
            in_projects = False
        if in_projects and len(line) > 15:
            projects.append(line[:300])
        elif "project" in low and len(line) > 25 and line not in projects:
            projects.append(line[:300])
    projects = projects[:8]

    # Name guess: first short line without @ / digits / common headings.
    name_guess = ""
    for line in lines[:5]:
        if "@" in line or any(ch.isdigit() for ch in line):
            continue
        if line.lower() in ("resume", "curriculum vitae", "cv"):
            continue
        if 2 <= len(line.split()) <= 5 and len(line) <= 60:
            name_guess = line
            break

    headline = ""
    for line in lines[1:6]:
        if line != name_guess and "@" not in line and len(line) <= 120 and not any(ch.isdigit() for ch in line):
            headline = line
            break

    return {
        "name_guess": name_guess,
        "headline": headline,
        "email": email_match.group(0) if email_match else "",
        "phone": phone,
        "skills": sorted(skills),
        "skill_evidence": skill_evidence,
        "experience_years": experience_years,
        "experience_evidence": experience_evidence,
        "education": education,
        "projects": projects,
    }
