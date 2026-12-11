"""Создание редактируемой курсовой. python generate_coursework.py [--assets].

Зависимости: authoring_requirements.txt. Обновление Word/PDF: finalize_word.ps1.
Скриншоты в assets сняты с работающего приложения и сохраняются при генерации.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.shared import Cm, Pt, RGBColor

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
STEM="Курсовая_работа_Тема_38_ВолгГТУ_2026"
REVIEW=HERE/"_review"


def el(name, **attrs):
    n=OxmlElement(name)
    for k,v in attrs.items():n.set(qn(k) if ":" in k else k,str(v))
    return n


def field(p,instruction,result="",bookmark=None):
    p.add_run()._r.append(el("w:fldChar",**{"w:fldCharType":"begin"}))
    ins=el("w:instrText");ins.set(qn("xml:space"),"preserve");ins.text=" "+instruction+" "
    p.add_run()._r.append(ins)
    p.add_run()._r.append(el("w:fldChar",**{"w:fldCharType":"separate"}))
    if bookmark:
        start=el("w:bookmarkStart",**{"w:id":bookmark[0],"w:name":bookmark[1]});p._p.append(start)
    p.add_run(str(result))
    if bookmark:p._p.append(el("w:bookmarkEnd",**{"w:id":bookmark[0]}))
    p.add_run()._r.append(el("w:fldChar",**{"w:fldCharType":"end"}))


def runmath(text):
    r=el("m:r");t=el("m:t");t.text=text;r.append(t);return r


def mexpr(*parts):
    e=el("m:e")
    for p in parts:e.append(runmath(p) if isinstance(p,str) else p)
    return e


def sub(base,index):
    s=el("m:sSub");s.append(mexpr(base));u=el("m:sub");u.append(runmath(index));s.append(u);return s


def sup(base,power):
    s=el("m:sSup");s.append(mexpr(base));u=el("m:sup");u.append(runmath(power));s.append(u);return s


def frac(num,den):
    f=el("m:f")
    for tag,parts in (("m:num",num),("m:den",den)):
        n=el(tag)
        for p in parts:n.append(runmath(p) if isinstance(p,str) else p)
        f.append(n)
    return f


def radical(parts):
    n=el("m:rad");pr=el("m:radPr");pr.append(el("m:degHide",**{"m:val":"1"}));n.append(pr);n.append(el("m:deg"));n.append(mexpr(*parts));return n


def overbar(base):
    n=el("m:bar");pr=el("m:barPr");pr.append(el("m:pos",**{"m:val":"top"}));n.append(pr);n.append(mexpr(base));return n


EQUATIONS={
 "next":[sub("t","i")," = ",frac([sub("k","i")," + 1"],[sub("s","i")])],
 "jitter":[sub("B","i")," = ",sub("A","i")," · U(1 − v, 1 + v)"],
 "defense":[sub("Q","ij")," = max(0, ",sub("B","i")," − ",sub("D","j"),")"],
 "critical":[sub("C","i")," = 1{r < ",sub("c","i"),"},   r ∼ U[0, 1)"],
 "raw":[sub("R","ij")," = ",sub("Q","ij")," · [1 + ",sub("C","i"),"(",sub("q","i")," − 1)]"],
 "actual":[sub("d","ij")," = min(",sub("R","ij"),", ",sub("h","j"),")"],
 "hp":[sub("h","j,new")," = max(0, ",sub("h","j,old")," − ",sub("d","ij"),")"],
 "wins":[sub("p̂","i")," = ",frac([sub("W","i")],["N"])],
 "draws":[sub("p̂","D")," = ",frac(["L"],["N"]),",   ",sub("p̂","A")," + ",sub("p̂","B")," + ",sub("p̂","D")," = 1"],
 "mean":[overbar("T")," = ",frac(["Σ",sub("T","r")],["N"]),",   ",sub(overbar("d"),"i")," = ",frac(["Σ",sub("d","i,r")],["N"])],
 "wilson_center":["a = 1 + ",frac([sup("z","2")],["N"]),",   m = ",frac(["p̂ + ",frac([sup("z","2")],["2N"])],["a"])],
 "wilson_radius":["r = ",frac(["z"],["a"])," · ",radical([frac(["p̂(1 − p̂)"],["N"])," + ",frac([sup("z","2")],["4",sup("N","2")])])],
 "wilson_ci":[sub("CI","95%")," = [max(0, m − r), min(1, m + r)]"],
 "score":["S = |",sub("p̂","A")," − ",sub("p̂","B"),"| + ",sub("p̂","D")],
 "step":["x′ = clip(x + δ · max(|x|, b) · f, ",sub("x","min"),", ",sub("x","max"),")"],
 "dps":[sub("DPS","i")," ≈ ",sub("s","i"),"(",sub("A","i")," − ",sub("D","j"),")[1 + ",sub("c","i"),"(",sub("q","i")," − 1)]"],
 "cost":[sub("N","total")," = 1000 + 300 + 48 · 300 + 1000 + 6 · 1000 + 1000 + 2 · 1000 = 25700"],
}


def number_style(doc):
    numbering=doc.part.numbering_part.element
    abstract=el("w:abstractNum",**{"w:abstractNumId":"40"})
    abstract.append(el("w:multiLevelType",**{"w:val":"multilevel"}))
    for level,text in ((0,"%1"),(1,"%1.%2")):
        lvl=el("w:lvl",**{"w:ilvl":str(level)})
        for tag,val in (("w:start","1"),("w:numFmt","decimal"),("w:lvlText",text),("w:lvlJc","left"),("w:suff","space")):
            lvl.append(el(tag,**{"w:val":val}))
        numbering_dummy=el("w:pPr");numbering_dummy.append(el("w:ind",**{"w:left":"0","w:hanging":"0"}));lvl.append(numbering_dummy)
        abstract.append(lvl)
    first_num=next((i for i,node in enumerate(numbering) if node.tag==qn("w:num")),len(numbering))
    numbering.insert(first_num,abstract)
    num=el("w:num",**{"w:numId":"40"});num.append(el("w:abstractNumId",**{"w:val":"40"}));numbering.append(num)
    abstract=el("w:abstractNum",**{"w:abstractNumId":"41"})
    abstract.append(el("w:multiLevelType",**{"w:val":"singleLevel"}))
    lvl=el("w:lvl",**{"w:ilvl":"0"})
    for tag,val in (("w:start","1"),("w:numFmt","decimal"),("w:lvlText","%1)"),("w:lvlJc","left"),("w:suff","space")):
        lvl.append(el(tag,**{"w:val":val}))
    pr=el("w:pPr");pr.append(el("w:ind",**{"w:left":"709","w:hanging":"354"}));lvl.append(pr)
    abstract.append(lvl)
    first_num=next((i for i,node in enumerate(numbering) if node.tag==qn("w:num")),len(numbering))
    numbering.insert(first_num,abstract)
    num=el("w:num",**{"w:numId":"41"});num.append(el("w:abstractNumId",**{"w:val":"41"}));numbering.append(num)


class Writer:
    def __init__(self):
        self.doc=Document();self.figures={};self.tables={};self.eq_count=0;self.headings=[]
        section=self.doc.sections[0]
        section.page_width=Cm(21);section.page_height=Cm(29.7)
        section.left_margin=Cm(3);section.right_margin=Cm(1.5)
        section.top_margin=Cm(2);section.bottom_margin=Cm(2)
        section.header_distance=Cm(0.8);section.footer_distance=Cm(1.1)
        section.different_first_page_header_footer=True
        for name in ("Normal","Title","Heading 1","Heading 2","Heading 3","Caption","TOC Heading"):
            s=self.doc.styles[name];s.font.name="Times New Roman";s.font.size=Pt(14);s.font.color.rgb=RGBColor(0,0,0)
            rf=s.element.get_or_add_rPr().get_or_add_rFonts()
            for a in list(rf.attrib):
                if "Theme" in a:del rf.attrib[a]
            rf.set(qn("w:eastAsia"),"Times New Roman");rf.set(qn("w:cs"),"Times New Roman")
            lang=el("w:lang",**{"w:val":"ru-RU"});s.element.get_or_add_rPr().append(lang)
        normal=self.doc.styles["Normal"].paragraph_format
        normal.alignment=WD_ALIGN_PARAGRAPH.JUSTIFY;normal.first_line_indent=Cm(1.25)
        normal.line_spacing=1.5;normal.space_before=Pt(0);normal.space_after=Pt(0);normal.widow_control=True
        for name in ("Heading 1","Heading 2","Heading 3"):
            s=self.doc.styles[name];s.font.bold=True;s.paragraph_format.first_line_indent=Cm(0)
            s.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.LEFT;s.paragraph_format.line_spacing=1.5
            s.paragraph_format.space_before=Pt(12);s.paragraph_format.space_after=Pt(8);s.paragraph_format.keep_with_next=True
        self.doc.styles["Heading 1"].paragraph_format.page_break_before=True
        for name in ("TOC 1","TOC 2"):
            s=self.doc.styles[name] if name in self.doc.styles else self.doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
            s.font.name="Times New Roman";s.font.size=Pt(12);s.font.color.rgb=RGBColor(0,0,0)
            f=s.paragraph_format;f.first_line_indent=Cm(0);f.line_spacing=1.05;f.space_before=Pt(0);f.space_after=Pt(3)
            f.left_indent=Cm(.4 if name=="TOC 2" else 0)
        caption=self.doc.styles["Caption"];caption.font.italic=False;caption.font.size=Pt(12)
        cf=caption.paragraph_format;cf.first_line_indent=Cm(0);cf.line_spacing=1.0;cf.space_after=Pt(8)
        code=self.doc.styles.add_style("Code",WD_STYLE_TYPE.PARAGRAPH)
        code.font.name="Consolas";code.font.size=Pt(9)
        code.paragraph_format.first_line_indent=Cm(0);code.paragraph_format.line_spacing=1.0
        code.paragraph_format.space_after=Pt(0)
        number_style(self.doc)
        fp=section.footer.paragraphs[0];fp.alignment=WD_ALIGN_PARAGRAPH.CENTER;fp.paragraph_format.first_line_indent=Cm(0)
        field(fp,"PAGE","1")
        update=el("w:updateFields",**{"w:val":"true"});self.doc.settings.element.append(update)
        self.doc.core_properties.title="Система игрового ИИ для симуляции боёв и настройки баланса"
        self.doc.core_properties.subject="Курсовая работа, тема №38, Игровой искусственный интеллект"
        self.doc.core_properties.author="";self.doc.core_properties.last_modified_by=""
        self.doc.core_properties.keywords="игровой баланс; событийное моделирование; Монте-Карло; Python"

    def rich(self,p,text):
        for part in re.split(r"(@(?:fig|tab)\([a-z_]+\))",text):
            match=re.fullmatch(r"@(fig|tab)\(([a-z_]+)\)",part)
            if match:field(p,f"REF {match[1]}_{match[2]} \\h","?")
            else:p.add_run(part)
        return p

    def p(self,text):return self.rich(self.doc.add_paragraph(),text)

    def numbered_list(self,items):
        for text in items:
            p=self.doc.add_paragraph()
            n=el("w:numPr");n.append(el("w:ilvl",**{"w:val":"0"}));n.append(el("w:numId",**{"w:val":"41"}))
            p._p.get_or_add_pPr().append(n)
            p.paragraph_format.left_indent=Cm(1.25)
            p.paragraph_format.first_line_indent=Cm(-0.625)
            self.rich(p,text)

    def h1(self,text,numbered=False):
        p=self.doc.add_paragraph(text,"Heading 1")
        if numbered:self.num(p,0)
        self.headings.append((1,text));return p

    def h2(self,text):
        p=self.doc.add_paragraph(text,"Heading 2");self.num(p,1);self.headings.append((2,text));return p

    def num(self,p,level):
        pr=p._p.get_or_add_pPr();n=el("w:numPr");n.append(el("w:ilvl",**{"w:val":level}));n.append(el("w:numId",**{"w:val":"40"}));pr.append(n)

    def figure(self,key,title,width=16.2):
        path=HERE/"assets"/(key+(".jpg" if key.startswith("ui_") else ".png"))
        crops={
            "ui_experiment":(80,330,460,380,13),"ui_classes":(80,210,555,490,13),
            "ui_analytics":(630,190,570,340,16.2),"ui_balance":(80,103,750,153,16.2),
            "ui_log":(80,435,630,282,16.2),"ui_export":(80,120,400,210,11),
        }
        if key in crops:width=crops[key][4]
        p=self.doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        pf=p.paragraph_format;pf.first_line_indent=Cm(0);pf.line_spacing=1;pf.space_before=Pt(6);pf.keep_with_next=True
        inline=p.add_run().add_picture(str(path),width=Cm(width))
        if key in crops:
            # Нативная обрезка Word сохраняет полный исходный снимок внутри DOCX.
            # Видимый фрагмент увеличен для читаемости при печати, без перерисовки UI.
            x,y,cw,ch,_=crops[key]
            inline.height=Cm(width*ch/cw)
            crop=el("a:srcRect",l=round(x/1280*100000),t=round(y/720*100000),
                    r=round((1280-x-cw)/1280*100000),b=round((720-y-ch)/720*100000))
            inline._inline.xpath(".//pic:blipFill")[0].insert(1,crop)
        for node in inline._inline.xpath(".//wp:docPr"):node.set("descr",title)
        no=len(self.figures)+1;self.figures[key]=no
        caption=self.doc.add_paragraph(style="Caption");caption.alignment=WD_ALIGN_PARAGRAPH.CENTER
        caption.add_run("Рисунок ");field(caption,"SEQ Figure \\* ARABIC",no,(1000+no,"fig_"+key));caption.add_run(" — "+title)

    def table(self,key,title,headers,rows,widths=None):
        no=len(self.tables)+1;self.tables[key]=no
        p=self.doc.add_paragraph(style="Caption");p.alignment=WD_ALIGN_PARAGRAPH.LEFT;p.paragraph_format.keep_with_next=True
        p.add_run("Таблица ");field(p,"SEQ Table \\* ARABIC",no,(2000+no,"tab_"+key));p.add_run(" — "+title)
        t=self.doc.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
        t.style="Table Grid"
        widths=widths or [16.5/len(headers)]*len(headers)
        for cell,txt in zip(t.rows[0].cells,headers):cell.text=txt
        t.rows[0]._tr.get_or_add_trPr().append(el("w:tblHeader"))
        for row in rows:
            for c,txt in zip(t.add_row().cells,row):c.text=str(txt)
        for row_index,row in enumerate(t.rows):
            row._tr.get_or_add_trPr().append(el("w:cantSplit"))
            for i,cell in enumerate(row.cells):
                cell.width=Cm(widths[i]);cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                for p in cell.paragraphs:
                    f=p.paragraph_format;f.first_line_indent=Cm(0);f.line_spacing=1.0;f.space_before=Pt(3);f.space_after=Pt(3)
                    f.alignment=WD_ALIGN_PARAGRAPH.LEFT
                    f.keep_with_next=row_index==0
                    for run in p.runs:run.font.name="Times New Roman";run.font.size=Pt(12);run.bold=row_index==0
                if row_index==0:cell._tc.get_or_add_tcPr().append(el("w:shd",**{"w:fill":"EEEEEE"}))
        for col,w in zip(t.columns,widths):col.width=Cm(w)
        return t

    def eq(self,key,description):
        self.eq_count+=1;p=self.doc.add_paragraph();p.paragraph_format.first_line_indent=Cm(0)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(7.7),WD_TAB_ALIGNMENT.CENTER)
        p.paragraph_format.tab_stops.add_tab_stop(Cm(16.4),WD_TAB_ALIGNMENT.RIGHT)
        p.paragraph_format.space_before=Pt(5);p.paragraph_format.space_after=Pt(5);p.paragraph_format.keep_with_next=True
        p.add_run("\t");math=el("m:oMath")
        for x in EQUATIONS[key]:math.append(runmath(x) if isinstance(x,str) else x)
        p._p.append(math);p.add_run(f"\t({self.eq_count})");self.p("где "+description)

    def code(self,text):
        lines=text.strip("\n").splitlines()
        for i,line in enumerate(lines):
            p=self.doc.add_paragraph(line,"Code");p.paragraph_format.keep_with_next=i<len(lines)-1

    def title_page(self):
        def line(text,bold=False,size=14,after=0,align=WD_ALIGN_PARAGRAPH.CENTER):
            p=self.doc.add_paragraph();p.alignment=align;f=p.paragraph_format
            f.first_line_indent=Cm(0);f.line_spacing=1.0;f.space_after=Pt(after)
            r=p.add_run(text);r.bold=bold;r.font.size=Pt(size);return p
        # Порядок блоков — официальный типовой бланк УМУ ВолгГТУ (2019),
        # размещённый на действующей странице /obrazovanie/umu/blanki/.
        line("Минобрнауки России",after=8)
        line("Федеральное государственное бюджетное образовательное учреждение\nвысшего образования\n«Волгоградский государственный технический университет»",after=20)
        line("Факультет: [название факультета]",after=8,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("Кафедра: [название кафедры]",after=20,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("ПОЯСНИТЕЛЬНАЯ ЗАПИСКА",bold=True,size=16,after=4)
        line("к курсовой работе",bold=True,after=18)
        line("по дисциплине «Игровой искусственный интеллект»",after=12,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("на тему №38 «Разработка системы игрового искусственного\nинтеллекта для симуляции боёв для настройки баланса»",after=8)
        line("Game Battle Balance Simulator",after=20)
        line("Студент: [ФИО студента]",after=8,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("Группа: [номер группы]",after=16,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("Руководитель работы: [ФИО преподавателя]",after=6,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("[должность преподавателя]",after=6,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("________________________  /  ________________________",size=12,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("подпись и дата подписания              инициалы и фамилия",size=10,after=16,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("Члены комиссии:",after=8,align=WD_ALIGN_PARAGRAPH.LEFT)
        for i in range(1,4):
            line(f"______________________  /  [ФИО члена комиссии {i}]",size=12,after=2,align=WD_ALIGN_PARAGRAPH.LEFT)
            line("подпись и дата подписания",size=10,after=7,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("Нормоконтролёр: [ФИО нормоконтролёра]",size=12,after=6,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("________________________  /  ________________________",size=12,align=WD_ALIGN_PARAGRAPH.LEFT)
        line("подпись и дата подписания              инициалы и фамилия",size=10,after=0,align=WD_ALIGN_PARAGRAPH.LEFT)
        city=line("Волгоград 2026 г.",after=0)
        city.paragraph_format.space_before=Pt(24)

    def toc(self):
        p=self.doc.add_paragraph("СОДЕРЖАНИЕ","TOC Heading");p.paragraph_format.page_break_before=True
        p.paragraph_format.alignment=WD_ALIGN_PARAGRAPH.CENTER;p.paragraph_format.first_line_indent=Cm(0)
        p=self.doc.add_paragraph();p.paragraph_format.first_line_indent=Cm(0)
        field(p,'TOC \\o "1-2" \\h \\z \\u',"")

    def bibliography(self):
        self.h1("СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ")
        for source in json.loads((HERE/"sources.json").read_text(encoding="utf-8")):
            p=self.doc.add_paragraph();f=p.paragraph_format;f.first_line_indent=Cm(0);f.line_spacing=1.0;f.space_after=Pt(6);f.keep_together=True
            p.add_run(f"{source['id']}. {source['text']} — URL: ")
            h=el("w:hyperlink");h.set(qn("r:id"),p.part.relate_to(source["url"],RT.HYPERLINK,is_external=True))
            r=el("w:r");pr=el("w:rPr");pr.append(el("w:rFonts",**{"w:ascii":"Times New Roman","w:hAnsi":"Times New Roman"}));pr.append(el("w:sz",**{"w:val":"24"}));r.append(pr)
            t=el("w:t");t.text=source["url"];r.append(t);h.append(r);p._p.append(h)
            p.add_run(" (дата обращения: 11.12.2026). — Текст : электронный.")


def audit_sources():
    paths=[ROOT/"README.md",*(ROOT/"docs").glob("*.md"),ROOT/"app.py",*(ROOT/"battle_sim").glob("*.py"),
           *(ROOT/"tests").glob("*.py"),ROOT/"data/default_classes.json",*(ROOT/"reports").glob("*.json"),
           *(ROOT/"reports").glob("*.csv"),ROOT/"reports/pytest.xml"]
    manifest={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    data={}
    for p in (ROOT/"reports").glob("*.json"):
        value=json.loads(p.read_text(encoding="utf-8"));data[p.stem]=value
        if "battles" in value:
            s=value["summary"]; rows=value["battles"]
            assert s["battles"]==len(rows)
            counts=Counter(r["winner"] for r in rows)
            assert all(counts[name]==v["wins"] for name,v in s["fighters"].items())
            assert abs(sum(r["duration"] for r in rows)/len(rows)-s["mean_duration"])<1e-10
            csvpath=p.with_suffix(".csv")
            if csvpath.exists():
                with csvpath.open(encoding="utf-8-sig",newline="") as f:crows=list(csv.DictReader(f))
                assert len(crows)==len(rows)
                assert all(int(c["seed"])==r["seed"] and c["winner"]==r["winner"] for c,r in zip(crows,rows))
    assert data["baseline"]["summary"]["fighters"]["Воин"]["wins"]==993
    assert data["after"]["summary"]["fighters"]["Воин"]["wins"]==533
    assert data["holdout_after"]["summary"]["fighters"]["Воин"]["wins"]==511
    assert data["summary"]["simulation_battles_total"]==25700
    xml=ET.parse(ROOT/"reports/pytest.xml").find("testsuite")
    assert xml is not None and xml.attrib["tests"]=="64" and xml.attrib["failures"]=="0"
    original_manifest=json.loads((HERE/"_review/source_manifest.json").read_text(encoding="utf-8"))
    assert manifest==original_manifest,"Исходные файлы проекта изменены относительно сохранённого манифеста"
    (REVIEW/"source_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    return data


def main():
    global REVIEW
    ap=argparse.ArgumentParser();ap.add_argument("--assets",action="store_true");ap.add_argument("--final",action="store_true");args=ap.parse_args()
    if args.final:REVIEW=HERE/"_review_final"
    REVIEW.mkdir(exist_ok=True)
    if args.assets:
        import build_assets
        build_assets.main()
    data=audit_sources()
    from coursework_text import write_main, write_appendices
    writer=Writer();writer.title_page();writer.toc();write_main(writer,data);writer.bibliography();write_appendices(writer,data)
    output=HERE/(STEM+("_FINAL" if args.final else "")+".docx");writer.doc.save(output)
    stats={"figures":len(writer.figures),"tables":len(writer.tables),"equations":writer.eq_count,
           "sources":16,"headings":writer.headings,"figure_keys":writer.figures,"table_keys":writer.tables,
           "body_words":sum(len(p.text.split()) for p in writer.doc.paragraphs)}
    (REVIEW/"document_structure.json").write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding="utf-8")
    print(output);print(json.dumps({k:v for k,v in stats.items() if isinstance(v,int)},ensure_ascii=False))


if __name__=="__main__":main()
