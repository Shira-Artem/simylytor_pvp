"""Техническая проверка финальных DOCX/PDF и растеризация страниц для просмотра."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from lxml import etree
from pypdf import PdfReader

HERE=Path(__file__).resolve().parent
NS={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main", "m":"http://schemas.openxmlformats.org/officeDocument/2006/math"}


def norm(text):return re.sub(r"[\s\-‐‑–—\u00ad]","",text).casefold()


def main():
    ap=argparse.ArgumentParser();ap.add_argument("--render",action="store_true");args=ap.parse_args()
    docx=next(HERE.glob("Курсовая*.docx"));pdf=docx.with_suffix(".pdf")
    native=json.loads((HERE/"_review/word_statistics.json").read_text(encoding="utf-8-sig"))
    structure=json.loads((HERE/"_review/document_structure.json").read_text(encoding="utf-8"))
    with ZipFile(docx) as z:
        document=etree.fromstring(z.read("word/document.xml"));styles=etree.fromstring(z.read("word/styles.xml"))
        footers=[etree.fromstring(z.read(name)) for name in z.namelist() if re.fullmatch(r"word/footer\d+\.xml",name)]
        alltext=" ".join(document.xpath("//w:t/text()",namespaces=NS))
        instructions=document.xpath("//w:instrText/text()",namespaces=NS)
        assert any("TOC " in x for x in instructions)
        assert len(document.xpath("//m:oMath",namespaces=NS))==16
        assert len(document.xpath("//w:tbl",namespaces=NS))==17
        assert len(document.xpath("//w:drawing",namespaces=NS))==16
        assert any("PAGE" in x for footer in footers for x in footer.xpath("//w:instrText/text()",namespaces=NS))
        assert not any(e in alltext for e in ("Ошибка!","Error!","@fig(","@tab(","[[TOC]]","Кр�"))
        assert len(document.xpath("//w:tblHeader",namespaces=NS))==17
        sec=document.find(".//w:sectPr",NS)
        margins=sec.find("w:pgMar",NS)
        expected={"left":1701,"right":850,"top":1134,"bottom":1134}
        actual={k:int(margins.get("{"+NS["w"]+"}"+k)) for k in expected}
        assert all(abs(actual[k]-v)<=1 for k,v in expected.items()),actual
        normal=styles.xpath('//w:style[w:name[@w:val="Normal"]]',namespaces=NS)[0]
        assert normal.xpath('./w:rPr/w:sz/@w:val',namespaces=NS)==["28"]
        assert normal.xpath('./w:rPr/w:rFonts/@w:ascii',namespaces=NS)==["Times New Roman"]
        assert normal.xpath('./w:pPr/w:spacing/@w:line',namespaces=NS)==["360"]
        assert normal.xpath('./w:pPr/w:ind/@w:firstLine',namespaces=NS)==["709"]
        assert document.xpath('//w:titlePg',namespaces=NS)
        titletext=" ".join(document.xpath('//w:body/w:p[position() < 18]//w:t/text()',namespaces=NS))
        placeholders=re.findall(r"\[[^\]]+\]",titletext)
        assert len(placeholders)==6,placeholders
        used=set()
        # Список источников исключён: проверяется применение номеров в основном тексте.
        for token in re.findall(r"\[([\d; –-]+)\]",alltext):
            used.update(int(x) for x in re.findall(r"\d+",token))
        assert set(range(1,17)).issubset(used)
        media=[n for n in z.namelist() if n.startswith("word/media/")]
        assert len(media)==16
    reader=PdfReader(pdf);pages=[p.extract_text() for p in reader.pages]
    assert len(pages)==native["pages"]
    heading_checks=[]
    for h in native["headings"]:
        ok=norm(h["title"]) in norm(pages[h["page"]-1])
        heading_checks.append({**h,"pdf_heading_found":ok})
        assert ok,h
    footer_checks=[]
    for i,page in enumerate(reader.pages,1):
        found=[]
        def visitor(text,cm,tm,font,size):
            value=text.strip()
            if tm[5]<50 and re.fullmatch(r"\d+",value):found.append(value)
        page.extract_text(visitor_text=visitor)
        if i==1:assert "1" not in found
        else:assert str(i) in found,(i,found)
        assert len(pages[i-1].strip())>70
        footer_checks.append({"page":i,"footer_numbers":found})
    toc_lines=[p for p in native["toc_text"].split("\r") if p.strip()]
    for h in native["headings"]:
        expectedtitle=norm((h["number"]+" " if h["number"] else "")+h["title"])
        entries=[line for line in toc_lines if expectedtitle in norm(line)]
        assert len(entries)==1,(h,entries)
        assert entries[0].rstrip().endswith(str(h["page"])),(h,entries)
    app_page=next(h["page"] for h in native["headings"] if h["title"].startswith("ПРИЛОЖЕНИЕ А"))
    current={}
    manifest=json.loads((HERE/"_review/source_manifest.json").read_text(encoding="utf-8"))
    for relative,digest in manifest.items():
        p=HERE.parent/relative;current[relative]=hashlib.sha256(p.read_bytes()).hexdigest()
        assert current[relative]==digest,"Source changed: "+relative
    result={"pages":len(pages),"pages_before_appendices":app_page-1,"appendix_pages":len(pages)-app_page+1,
            "figures":16,"tables":17,"equations":16,"sources":16,"toc_entries":len(heading_checks),
            "placeholders":placeholders,"margins_twips":actual,"source_files_unchanged":len(manifest),
            "heading_checks":heading_checks,"footer_checks":footer_checks,
            "docx_sha256":hashlib.sha256(docx.read_bytes()).hexdigest(),"pdf_sha256":hashlib.sha256(pdf.read_bytes()).hexdigest()}
    (HERE/"_review/technical_audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    (HERE/"_review/pdf_text.txt").write_text("\n\n".join(f"СТРАНИЦА {i+1}\n{t}" for i,t in enumerate(pages)),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if isinstance(v,int)},ensure_ascii=False))
    if args.render:
        from pdf2image import convert_from_path
        out=HERE/"_review/pages";out.mkdir(exist_ok=True)
        poppler=Path(r"C:\Users\Shira\.cache\codex-runtimes\codex-primary-runtime\dependencies\native\poppler\Library\bin")
        paths=convert_from_path(str(pdf),dpi=110,fmt="png",output_folder=str(out),output_file="page",paths_only=True,
                                poppler_path=str(poppler),thread_count=2)
        for i,path in enumerate(paths,1):Path(path).replace(out/f"page-{i:02}.png")
        for stale in out.glob("page-*.png"):
            if re.fullmatch(r"page-\d+\.png",stale.name) and int(stale.stem.split("-")[1])>len(paths):stale.unlink()
        print("Rendered",len(paths),"pages")


if __name__=="__main__":main()
