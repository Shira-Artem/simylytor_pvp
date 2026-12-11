"""Проверки сохранности формул, резервной копии и исходных материалов."""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import re
from lxml import etree

here = Path(__file__).resolve().parent
root = here.parent
ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main", "m": "http://schemas.openxmlformats.org/officeDocument/2006/math"}
old_audit = json.loads((root / "_review/technical_audit.json").read_text(encoding="utf-8"))
old_doc = root / "backups/stage2_2026-12-11/Курсовая_работа_Тема_38_ВолгГТУ_2026.docx"
old_pdf = old_doc.with_suffix(".pdf")
assert hashlib.sha256(old_doc.read_bytes()).hexdigest() == old_audit["docx_sha256"]
assert hashlib.sha256(old_pdf.read_bytes()).hexdigest() == old_audit["pdf_sha256"]

def read_math(path):
    with ZipFile(path) as archive:
        tree = etree.fromstring(archive.read("word/document.xml"))
        expressions = ["".join(m.xpath(".//m:t/text()", namespaces=ns)) for m in tree.xpath("//m:oMath", namespaces=ns)]
        return expressions, tree, archive.namelist()

old_math, _, _ = read_math(old_doc)
new_math, tree, names = read_math(next(root.glob("Курсовая*_FINAL.docx")))
assert len(new_math) == 16 and old_math == new_math
assert not tree.xpath("//w:ins | //w:del | //w:commentRangeStart | //w:commentReference", namespaces=ns)
assert not any(re.fullmatch(r"word/comments\d*\.xml", name) for name in names)
equation_numbers = []
for p in tree.xpath("//w:p[m:oMath]", namespaces=ns):
    text = "".join(p.xpath(".//w:t/text()", namespaces=ns))
    equation_numbers.append(int(re.search(r"\((\d+)\)", text).group(1)))
assert equation_numbers == list(range(1, 17))
result = {"backup_docx_exact_sha256": old_audit["docx_sha256"], "backup_pdf_exact_sha256": old_audit["pdf_sha256"],
          "editable_equations_preserved": 16, "equation_numbers": equation_numbers,
          "equations_identical_to_stage2": True, "comments_and_tracked_changes": 0,
          "equation_texts": new_math}
(here / "integrity_checks.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print("Stage 2 backup exact; 16 OMML equations preserved; equation numbers 1–16; no comments/revisions.")
