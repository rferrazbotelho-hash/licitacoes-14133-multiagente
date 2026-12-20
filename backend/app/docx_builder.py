from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image

from app.models import InstitutionalProfile

# ==============================================================================
# Constantes de Padrão Oficial A4 / ABNT (Seção 5 do Projeto)
# ==============================================================================
A4_WIDTH_CM = 21.0
A4_HEIGHT_CM = 29.7

MARGIN_TOP_CM = 3.0
MARGIN_LEFT_CM = 3.0
MARGIN_BOTTOM_CM = 2.0
MARGIN_RIGHT_CM = 2.0

PORTRAIT_USABLE_WIDTH_CM = A4_WIDTH_CM - MARGIN_LEFT_CM - MARGIN_RIGHT_CM  # 16.0 cm
LANDSCAPE_USABLE_WIDTH_CM = A4_HEIGHT_CM - MARGIN_LEFT_CM - MARGIN_RIGHT_CM  # 24.7 cm

FONT_NAME = "Arial"
COLOR_TEXT = RGBColor(0x1A, 0x1A, 0x1A)
COLOR_MUTED = RGBColor(0x4A, 0x4A, 0x4A)
COLOR_HEADER_DARK = RGBColor(0x11, 0x22, 0x3A)
COLOR_ALERT = RGBColor(0x8B, 0x1E, 0x1E)
HEADER_SHADING_HEX = "E6E6E6"
SUBHEADER_SHADING_HEX = "F4F5F7"
ZEBRA_SHADING_HEX = "FAFAFA"
BORDER_COLOR_HEX = "9E9E9E"

MESES_PT = {
    1: "janeiro",
    2: "fevereiro",
    3: "março",
    4: "abril",
    5: "maio",
    6: "junho",
    7: "julho",
    8: "agosto",
    9: "setembro",
    10: "outubro",
    11: "novembro",
    12: "dezembro",
}


def format_brl(value: Optional[float]) -> str:
    if value is None:
        return "R$ 0,00"
    formatted = f"{value:,.2f}"
    return "R$ " + formatted.replace(",", "X").replace(".", ",").replace("X", ".")


def format_qty(value: float) -> str:
    if float(value).is_integer():
        return f"{int(value):,}".replace(",", ".")
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def format_date_extenso(dt: Optional[datetime] = None) -> str:
    dt = dt or datetime.now()
    return f"{dt.day} de {MESES_PT[dt.month]} de {dt.year}"


def _set_run_font(
    run,
    size_pt: float = 11.0,
    bold: bool = False,
    italic: bool = False,
    color: RGBColor = COLOR_TEXT,
    font_name: str = FONT_NAME,
) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    run.font.color.rgb = color
    r_pr = run._r.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    r_fonts.set(qn("w:ascii"), font_name)
    r_fonts.set(qn("w:hAnsi"), font_name)
    r_fonts.set(qn("w:cs"), font_name)
    r_fonts.set(qn("w:eastAsia"), font_name)


def _set_cell_shading(cell, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(existing)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def _set_cell_margins(cell, top: int = 70, bottom: int = 70, left: int = 100, right: int = 100) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:tcMar")):
        tc_pr.remove(existing)
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_table_borders(
    table,
    color: str = BORDER_COLOR_HEX,
    sz: str = "4",
    val: str = "single",
) -> None:
    tbl_pr = table._tbl.tblPr
    for existing in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(existing)
    borders_xml = (
        f'<w:tblBorders {nsdecls("w")}>'
        f'  <w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:left w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:right w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'  <w:insideV w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f"</w:tblBorders>"
    )
    tbl_pr.append(parse_xml(borders_xml))


def _set_table_no_borders(table, bottom_border_hex: Optional[str] = None, top_border_hex: Optional[str] = None) -> None:
    tbl_pr = table._tbl.tblPr
    for existing in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(existing)
    top_xml = (
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{top_border_hex}"/>'
        if top_border_hex
        else '<w:top w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
    )
    bottom_xml = (
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{bottom_border_hex}"/>'
        if bottom_border_hex
        else '<w:bottom w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
    )
    borders_xml = (
        f'<w:tblBorders {nsdecls("w")}>'
        f"  {top_xml}"
        f'  <w:left w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f"  {bottom_xml}"
        f'  <w:right w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:insideH w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f'  <w:insideV w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
        f"</w:tblBorders>"
    )
    tbl_pr.append(parse_xml(borders_xml))


def _set_row_header(row) -> None:
    """Enables automatic table header repetition across page breaks (<w:tblHeader/>)."""
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:tblHeader")) is None:
        tr_pr.append(OxmlElement("w:tblHeader"))


def _set_row_cant_split(row) -> None:
    """Prevents a table row from splitting awkwardly across pages (<w:cantSplit/>)."""
    tr_pr = row._tr.get_or_add_trPr()
    if tr_pr.find(qn("w:cantSplit")) is None:
        tr_pr.append(OxmlElement("w:cantSplit"))


def _add_page_number_field(paragraph, field_name: str) -> None:
    """Inserts native Word XML fields such as PAGE or NUMPAGES."""
    run = paragraph.add_run()
    _set_run_font(run, size_pt=8.0, color=COLOR_MUTED)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")

    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {field_name} "

    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")

    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")

    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(fld_end)


def _compute_image_size_cm(image_path: Path, max_w_cm: float = 1.9, max_h_cm: float = 1.9) -> tuple[float, float]:
    try:
        with Image.open(image_path) as img:
            w, h = img.size
            if w <= 0 or h <= 0:
                return max_w_cm, max_h_cm
            ratio = min(max_w_cm / w, max_h_cm / h)
            return w * ratio, h * ratio
    except Exception:
        return max_w_cm, max_h_cm


class OfficialDocxBuilder:
    """
    Motor centralizado de documentos Word (.docx) em padrão oficial A4 / ABNT
    para todos os 8 bots da esteira da Lei nº 14.133/2021.
    """

    def __init__(
        self,
        profile: InstitutionalProfile,
        process_number: str,
        brasao_path: Optional[Path] = None,
        emission_date: Optional[datetime] = None,
    ) -> None:
        self.profile = profile
        self.process_number = process_number
        self.brasao_path = brasao_path if (brasao_path and brasao_path.exists()) else None
        self.emission_date = emission_date or datetime.now()
        self.doc = Document()
        self.preview_sections: list[dict] = []

        self._configure_base_styles()
        self._configure_section(self.doc.sections[0], landscape=False)

    def _configure_base_styles(self) -> None:
        normal = self.doc.styles["Normal"]
        normal.font.name = FONT_NAME
        normal.font.size = Pt(11)
        normal.font.color.rgb = COLOR_TEXT
        normal.paragraph_format.line_spacing = 1.15
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r_pr = normal.element.get_or_add_rPr()
        r_fonts = r_pr.find(qn("w:rFonts"))
        if r_fonts is None:
            r_fonts = OxmlElement("w:rFonts")
            r_pr.insert(0, r_fonts)
        r_fonts.set(qn("w:ascii"), FONT_NAME)
        r_fonts.set(qn("w:hAnsi"), FONT_NAME)
        r_fonts.set(qn("w:cs"), FONT_NAME)

    def _configure_section(self, section, landscape: bool = False) -> None:
        if landscape:
            section.orientation = WD_ORIENT.LANDSCAPE
            section.page_width = Cm(A4_HEIGHT_CM)
            section.page_height = Cm(A4_WIDTH_CM)
            usable_width = LANDSCAPE_USABLE_WIDTH_CM
        else:
            section.orientation = WD_ORIENT.PORTRAIT
            section.page_width = Cm(A4_WIDTH_CM)
            section.page_height = Cm(A4_HEIGHT_CM)
            usable_width = PORTRAIT_USABLE_WIDTH_CM

        # Margens ABNT / Oficiais: Superior 3,0cm, Esquerda 3,0cm, Inferior 2,0cm, Direita 2,0cm
        section.top_margin = Cm(MARGIN_TOP_CM)
        section.left_margin = Cm(MARGIN_LEFT_CM)
        section.bottom_margin = Cm(MARGIN_BOTTOM_CM)
        section.right_margin = Cm(MARGIN_RIGHT_CM)
        section.header_distance = Cm(1.0)
        section.footer_distance = Cm(1.0)

        section.header.is_linked_to_previous = False
        section.footer.is_linked_to_previous = False

        self._build_header(section.header, usable_width)
        self._build_footer(section.footer, usable_width)

    def _build_header(self, header, usable_width_cm: float) -> None:
        # Clear default empty paragraph
        for p in list(header.paragraphs):
            p.text = ""
        first_p = header.paragraphs[0]
        first_p.paragraph_format.space_before = Pt(0)
        first_p.paragraph_format.space_after = Pt(0)
        # Remove extra empty line height by placing table directly after minimizing first_p
        first_p._element.getparent().remove(first_p._element)

        has_brasao = self.brasao_path is not None
        table = header.add_table(rows=1, cols=2 if has_brasao else 1, width=Cm(usable_width_cm))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        _set_table_no_borders(table, bottom_border_hex="2B3A4E")

        if has_brasao:
            logo_col_cm = 2.4
            text_col_cm = usable_width_cm - logo_col_cm
            cell_logo = table.cell(0, 0)
            cell_text = table.cell(0, 1)
            cell_logo.width = Cm(logo_col_cm)
            cell_text.width = Cm(text_col_cm)
            cell_logo.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            cell_text.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_margins(cell_logo, top=20, bottom=80, left=0, right=60)
            _set_cell_margins(cell_text, top=20, bottom=80, left=60, right=0)

            p_logo = cell_logo.paragraphs[0]
            p_logo.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p_logo.paragraph_format.space_after = Pt(0)
            w_cm, h_cm = _compute_image_size_cm(self.brasao_path, max_w_cm=1.9, max_h_cm=1.9)
            p_logo.add_run().add_picture(str(self.brasao_path), width=Cm(w_cm), height=Cm(h_cm))
            text_align = WD_ALIGN_PARAGRAPH.CENTER
        else:
            cell_text = table.cell(0, 0)
            cell_text.width = Cm(usable_width_cm)
            cell_text.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_margins(cell_text, top=20, bottom=80, left=0, right=0)
            text_align = WD_ALIGN_PARAGRAPH.CENTER

        p1 = cell_text.paragraphs[0]
        p1.alignment = text_align
        p1.paragraph_format.space_before = Pt(0)
        p1.paragraph_format.space_after = Pt(1)
        p1.paragraph_format.line_spacing = 1.05
        r1 = p1.add_run(self.profile.prefeitura_nome.upper())
        _set_run_font(r1, size_pt=10.5, bold=True, color=COLOR_HEADER_DARK)

        p2 = cell_text.add_paragraph()
        p2.alignment = text_align
        p2.paragraph_format.space_before = Pt(0)
        p2.paragraph_format.space_after = Pt(1)
        p2.paragraph_format.line_spacing = 1.05
        r2 = p2.add_run(self.profile.secretaria_demandante)
        _set_run_font(r2, size_pt=9.0, bold=True, color=COLOR_TEXT)

        p3 = cell_text.add_paragraph()
        p3.alignment = text_align
        p3.paragraph_format.space_before = Pt(0)
        p3.paragraph_format.space_after = Pt(0)
        p3.paragraph_format.line_spacing = 1.05
        r3 = p3.add_run(f"CNPJ: {self.profile.cnpj}  |  {self.profile.endereco}")
        _set_run_font(r3, size_pt=8.0, color=COLOR_MUTED)

    def _build_footer(self, footer, usable_width_cm: float) -> None:
        first_p = footer.paragraphs[0]
        first_p._element.getparent().remove(first_p._element)

        table = footer.add_table(rows=1, cols=2, width=Cm(usable_width_cm))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        _set_table_no_borders(table, top_border_hex="999999")

        left_w = usable_width_cm * 0.72
        right_w = usable_width_cm * 0.28
        c_left = table.cell(0, 0)
        c_right = table.cell(0, 1)
        c_left.width = Cm(left_w)
        c_right.width = Cm(right_w)
        _set_cell_margins(c_left, top=60, bottom=0, left=0, right=40)
        _set_cell_margins(c_right, top=60, bottom=0, left=40, right=0)

        p_left = c_left.paragraphs[0]
        p_left.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p_left.paragraph_format.space_after = Pt(0)
        r_left = p_left.add_run(
            f"Processo Administrativo nº {self.process_number}  •  "
            f"Emitido em {self.emission_date.strftime('%d/%m/%Y às %H:%M')}"
        )
        _set_run_font(r_left, size_pt=8.0, color=COLOR_MUTED)

        p_right = c_right.paragraphs[0]
        p_right.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p_right.paragraph_format.space_after = Pt(0)
        r_p1 = p_right.add_run("Página ")
        _set_run_font(r_p1, size_pt=8.0, color=COLOR_MUTED)
        _add_page_number_field(p_right, "PAGE")
        r_p2 = p_right.add_run(" de ")
        _set_run_font(r_p2, size_pt=8.0, color=COLOR_MUTED)
        _add_page_number_field(p_right, "NUMPAGES")

    # ==========================================================================
    # Quebras de Seção (Retrato <-> Paisagem para tabelas extensas)
    # ==========================================================================
    def begin_landscape_section(self) -> None:
        new_sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        self._configure_section(new_sec, landscape=True)

    def end_landscape_section(self) -> None:
        new_sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        self._configure_section(new_sec, landscape=False)

    def add_page_break(self) -> None:
        self.doc.add_page_break()

    # ==========================================================================
    # Elementos Tipográficos Padronizados
    # ==========================================================================
    def add_document_title(self, title: str, subtitle: Optional[str] = None, legal_basis: Optional[str] = None) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.keep_with_next = True
        r = p.add_run(title.upper())
        _set_run_font(r, size_pt=12.5, bold=True, color=COLOR_HEADER_DARK)

        if subtitle:
            ps = self.doc.add_paragraph()
            ps.alignment = WD_ALIGN_PARAGRAPH.CENTER
            ps.paragraph_format.space_before = Pt(0)
            ps.paragraph_format.space_after = Pt(2)
            ps.paragraph_format.keep_with_next = True
            rs = ps.add_run(subtitle)
            _set_run_font(rs, size_pt=10.5, bold=True, color=COLOR_TEXT)

        if legal_basis:
            pl = self.doc.add_paragraph()
            pl.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pl.paragraph_format.space_before = Pt(0)
            pl.paragraph_format.space_after = Pt(10)
            pl.paragraph_format.keep_with_next = True
            rl = pl.add_run(legal_basis)
            _set_run_font(rl, size_pt=9.5, italic=True, color=COLOR_MUTED)

        self.preview_sections.append(
            {
                "type": "doc_title",
                "title": title,
                "subtitle": subtitle,
                "legal_basis": legal_basis,
            }
        )

    def add_heading(self, text: str, level: int = 1) -> None:
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(12 if level == 1 else 8)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text.upper() if level == 1 else text)
        _set_run_font(
            r,
            size_pt=12.0 if level == 1 else 11.0,
            bold=True,
            color=COLOR_HEADER_DARK if level == 1 else COLOR_TEXT,
        )
        self.preview_sections.append({"type": "heading", "level": level, "text": text})

    def add_paragraph(
        self,
        text: str,
        bold_prefix: Optional[str] = None,
        align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.JUSTIFY,
        italic: bool = False,
        space_after_pt: float = 6.0,
    ) -> None:
        p = self.doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(space_after_pt)
        if bold_prefix:
            rp = p.add_run(bold_prefix)
            _set_run_font(rp, size_pt=11.0, bold=True)
        r = p.add_run(text)
        _set_run_font(r, size_pt=11.0, italic=italic)
        self.preview_sections.append(
            {
                "type": "paragraph",
                "bold_prefix": bold_prefix,
                "text": text,
            }
        )

    def add_bullet_list(self, items: Iterable[str]) -> None:
        collected: list[str] = []
        for item in items:
            collected.append(item)
            p = self.doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.left_indent = Cm(0.75)
            p.paragraph_format.first_line_indent = Cm(-0.35)
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(3)
            r_bullet = p.add_run("•  ")
            _set_run_font(r_bullet, size_pt=11.0, bold=True)
            r_txt = p.add_run(item)
            _set_run_font(r_txt, size_pt=11.0)
        self.preview_sections.append({"type": "bullets", "items": collected})

    def add_callout_box(self, title: str, text: str, alert: bool = False) -> None:
        usable_w = (
            LANDSCAPE_USABLE_WIDTH_CM
            if self.doc.sections[-1].orientation == WD_ORIENT.LANDSCAPE
            else PORTRAIT_USABLE_WIDTH_CM
        )
        tbl = self.doc.add_table(rows=1, cols=1)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        _set_table_borders(tbl, color="B85C5C" if alert else "8B9BB0", sz="6")
        cell = tbl.cell(0, 0)
        cell.width = Cm(usable_w)
        _set_cell_shading(cell, "FDF2F2" if alert else SUBHEADER_SHADING_HEX)
        _set_cell_margins(cell, top=90, bottom=90, left=130, right=130)
        _set_row_cant_split(tbl.rows[0])

        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_after = Pt(0)
        rt = p.add_run(f"{title}: ")
        _set_run_font(rt, size_pt=10.0, bold=True, color=COLOR_ALERT if alert else COLOR_HEADER_DARK)
        rb = p.add_run(text)
        _set_run_font(rb, size_pt=10.0, color=COLOR_TEXT)

        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.space_before = Pt(0)
        spacer.paragraph_format.space_after = Pt(4)

        self.preview_sections.append(
            {"type": "callout", "title": title, "text": text, "alert": alert}
        )

    def add_key_value_table(self, rows: list[tuple[str, str]]) -> None:
        usable_w = (
            LANDSCAPE_USABLE_WIDTH_CM
            if self.doc.sections[-1].orientation == WD_ORIENT.LANDSCAPE
            else PORTRAIT_USABLE_WIDTH_CM
        )
        tbl = self.doc.add_table(rows=len(rows), cols=2)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        _set_table_borders(tbl, color=BORDER_COLOR_HEX, sz="4")

        col1_w = usable_w * 0.32
        col2_w = usable_w * 0.68

        for idx, (label, value) in enumerate(rows):
            row = tbl.rows[idx]
            _set_row_cant_split(row)
            c0, c1 = row.cells[0], row.cells[1]
            c0.width = Cm(col1_w)
            c1.width = Cm(col2_w)
            _set_cell_shading(c0, HEADER_SHADING_HEX)
            _set_cell_margins(c0, top=65, bottom=65, left=95, right=95)
            _set_cell_margins(c1, top=65, bottom=65, left=95, right=95)
            c0.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            c1.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

            p0 = c0.paragraphs[0]
            p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p0.paragraph_format.space_after = Pt(0)
            p0.paragraph_format.line_spacing = 1.05
            _set_run_font(p0.add_run(label), size_pt=9.0, bold=True)

            p1 = c1.paragraphs[0]
            p1.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p1.paragraph_format.space_after = Pt(0)
            p1.paragraph_format.line_spacing = 1.05
            _set_run_font(p1.add_run(value), size_pt=9.0)

        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.space_before = Pt(0)
        spacer.paragraph_format.space_after = Pt(4)

        self.preview_sections.append({"type": "kv_table", "rows": rows})

    def add_table(
        self,
        headers: list[str],
        rows: list[list[str]],
        col_widths_ratio: Optional[list[float]] = None,
        alignments: Optional[list[str]] = None,
        font_size_pt: float = 9.0,
        highlight_last_row: bool = False,
    ) -> None:
        """
        Tabela oficial com fonte 9pt, cabeçalho sombreado #E6E6E6, bordas finas
        e repetição automática do cabeçalho em quebras de página (<w:tblHeader/>).
        """
        usable_w = (
            LANDSCAPE_USABLE_WIDTH_CM
            if self.doc.sections[-1].orientation == WD_ORIENT.LANDSCAPE
            else PORTRAIT_USABLE_WIDTH_CM
        )
        num_cols = len(headers)
        if col_widths_ratio and len(col_widths_ratio) == num_cols:
            total_r = sum(col_widths_ratio)
            widths = [usable_w * (r / total_r) for r in col_widths_ratio]
        else:
            widths = [usable_w / num_cols] * num_cols

        align_map = {
            "left": WD_ALIGN_PARAGRAPH.LEFT,
            "center": WD_ALIGN_PARAGRAPH.CENTER,
            "right": WD_ALIGN_PARAGRAPH.RIGHT,
            "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
        }

        tbl = self.doc.add_table(rows=1 + len(rows), cols=num_cols)
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        _set_table_borders(tbl, color=BORDER_COLOR_HEX, sz="4")

        # Header Row
        hdr_row = tbl.rows[0]
        _set_row_header(hdr_row)
        _set_row_cant_split(hdr_row)
        for c_idx, h_text in enumerate(headers):
            cell = hdr_row.cells[c_idx]
            cell.width = Cm(widths[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _set_cell_shading(cell, HEADER_SHADING_HEX)
            _set_cell_margins(cell, top=75, bottom=75, left=80, right=80)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05
            _set_run_font(p.add_run(h_text), size_pt=font_size_pt, bold=True)

        # Data Rows
        for r_idx, row_vals in enumerate(rows):
            row = tbl.rows[r_idx + 1]
            _set_row_cant_split(row)
            is_last = highlight_last_row and (r_idx == len(rows) - 1)
            for c_idx in range(num_cols):
                val = str(row_vals[c_idx]) if c_idx < len(row_vals) else ""
                cell = row.cells[c_idx]
                cell.width = Cm(widths[c_idx])
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                if is_last:
                    _set_cell_shading(cell, HEADER_SHADING_HEX)
                elif r_idx % 2 == 1:
                    _set_cell_shading(cell, ZEBRA_SHADING_HEX)
                _set_cell_margins(cell, top=60, bottom=60, left=75, right=75)
                p = cell.paragraphs[0]
                if alignments and c_idx < len(alignments):
                    p.alignment = align_map.get(alignments[c_idx], WD_ALIGN_PARAGRAPH.LEFT)
                else:
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.05
                _set_run_font(p.add_run(val), size_pt=font_size_pt, bold=is_last)

        spacer = self.doc.add_paragraph()
        spacer.paragraph_format.space_before = Pt(0)
        spacer.paragraph_format.space_after = Pt(4)

        self.preview_sections.append(
            {
                "type": "table",
                "headers": headers,
                "rows": rows,
                "landscape": self.doc.sections[-1].orientation == WD_ORIENT.LANDSCAPE,
                "highlight_last_row": highlight_last_row,
            }
        )

    def add_signature_block(self, signers: list[tuple[str, str]]) -> None:
        """Insere local, data por extenso e campos de assinatura centralizados ao final de cada peça."""
        p_date = self.doc.add_paragraph()
        p_date.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_date.paragraph_format.space_before = Pt(18)
        p_date.paragraph_format.space_after = Pt(22)
        p_date.paragraph_format.keep_with_next = True
        r_date = p_date.add_run(
            f"{self.profile.municipio_uf}, {format_date_extenso(self.emission_date)}."
        )
        _set_run_font(r_date, size_pt=11.0)

        usable_w = (
            LANDSCAPE_USABLE_WIDTH_CM
            if self.doc.sections[-1].orientation == WD_ORIENT.LANDSCAPE
            else PORTRAIT_USABLE_WIDTH_CM
        )

        # Render signers in rows of up to 2 columns cleanly
        for i in range(0, len(signers), 2):
            pair = signers[i : i + 2]
            cols = len(pair)
            tbl = self.doc.add_table(rows=1, cols=cols)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            tbl.autofit = False
            _set_table_no_borders(tbl)
            _set_row_cant_split(tbl.rows[0])

            col_w = usable_w / cols
            for c_idx, (name, role) in enumerate(pair):
                cell = tbl.cell(0, c_idx)
                cell.width = Cm(col_w)
                _set_cell_margins(cell, top=120, bottom=60, left=100, right=100)
                p = cell.paragraphs[0]
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.space_before = Pt(10)
                p.paragraph_format.space_after = Pt(2)
                p.paragraph_format.keep_together = True
                _set_run_font(p.add_run("________________________________________\n"), size_pt=10.0)
                _set_run_font(p.add_run(f"{name}\n"), size_pt=10.5, bold=True)
                _set_run_font(p.add_run(role), size_pt=9.5, color=COLOR_MUTED)

        self.preview_sections.append(
            {
                "type": "signatures",
                "location_date": f"{self.profile.municipio_uf}, {format_date_extenso(self.emission_date)}.",
                "signers": [{"name": n, "role": r} for n, r in signers],
            }
        )

    def save(self, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        self.doc.save(str(output_path))
        return output_path
