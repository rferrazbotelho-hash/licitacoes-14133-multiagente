from __future__ import annotations

import csv
import io
import re
from typing import Optional

from openpyxl import load_workbook

from app.models import ItemInput


def _parse_float(raw: str | int | float) -> float:
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip()
    if not text:
        raise ValueError("Quantidade vazia")
    # Brazilian format 1.250,50 -> 1250.50
    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        text = text.replace(",", ".")
    return float(text)


def _extract_catmat_code(description: str) -> Optional[str]:
    match = re.search(r"\b(?:CATMAT|CATSER|BR)\s*[:#-]?\s*(\d{4,7})\b", description, re.IGNORECASE)
    if match:
        return match.group(1)
    return None


def _is_header_row(cols: list[str]) -> bool:
    joined = " ".join(c.strip().lower() for c in cols if c)
    return ("descri" in joined and ("unid" in joined or "quant" in joined)) or (
        cols and cols[0].strip().lower() in {"item", "nº", "n°", "num", "#"}
    )


def parse_items_from_text(raw_text: str) -> list[ItemInput]:
    """
    Parses free-text item lists supporting:
    - Pipe-separated: `1 | Papel A4 75g | Resma | 200`
    - Semicolon-separated: `1; Papel A4 75g; Resma; 200`
    - Tab-separated (pasted from Excel/Sheets)
    - 3-column shorthand without item index: `Papel A4 75g | Resma | 200`
    - Optional 5th column for CATMAT/CATSER code
    """
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    items: list[ItemInput] = []
    auto_idx = 1

    for line in lines:
        if "|" in line:
            parts = [p.strip() for p in line.split("|")]
        elif "\t" in line:
            parts = [p.strip() for p in line.split("\t")]
        elif ";" in line:
            parts = [p.strip() for p in line.split(";")]
        else:
            # Try CSV comma split only if 3-5 parts
            parts = [p.strip() for p in next(csv.reader([line]))]

        parts = [p for p in parts if p != ""]
        if len(parts) < 3:
            continue
        if _is_header_row(parts):
            continue

        # Detect if first column is numeric item index
        first_is_int = bool(re.fullmatch(r"\d+", parts[0]))
        codigo_catalogo: Optional[str] = None

        try:
            if first_is_int and len(parts) >= 4:
                item_num = int(parts[0])
                descricao = parts[1]
                unidade = parts[2]
                quantidade = _parse_float(parts[3])
                if len(parts) >= 5 and parts[4]:
                    codigo_catalogo = re.sub(r"\D", "", parts[4]) or None
            else:
                item_num = auto_idx
                descricao = parts[0]
                unidade = parts[1]
                quantidade = _parse_float(parts[2])
                if len(parts) >= 4 and parts[3]:
                    codigo_catalogo = re.sub(r"\D", "", parts[3]) or None
        except ValueError:
            continue

        if not codigo_catalogo:
            codigo_catalogo = _extract_catmat_code(descricao)

        if descricao and unidade and quantidade > 0:
            items.append(
                ItemInput(
                    item=item_num,
                    descricao=descricao,
                    unidade=unidade.upper() if len(unidade) <= 5 else unidade,
                    quantidade=quantidade,
                    codigo_catalogo=codigo_catalogo,
                )
            )
            auto_idx = max(auto_idx + 1, item_num + 1)

    if not items:
        raise ValueError(
            "Não foi possível interpretar nenhum item válido. Use o formato: "
            "'Item | Descrição | Unidade | Quantidade' (um item por linha)."
        )
    return items


def parse_items_from_csv(content: bytes) -> list[ItemInput]:
    for encoding in ("utf-8-sig", "latin-1", "cp1252"):
        try:
            text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("Não foi possível decodificar o arquivo CSV.")

    # Sniff delimiter
    sample = text[:2048]
    delimiter = ";" if sample.count(";") >= sample.count(",") else ","
    if sample.count("\t") > max(sample.count(";"), sample.count(",")):
        delimiter = "\t"

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    normalized_lines: list[str] = []
    for row in reader:
        cleaned = [cell.strip() for cell in row]
        if any(cleaned):
            normalized_lines.append(" | ".join(cleaned))
    return parse_items_from_text("\n".join(normalized_lines))


def parse_items_from_xlsx(content: bytes) -> list[ItemInput]:
    wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
    ws = wb.active
    if ws is None:
        raise ValueError("Planilha Excel sem aba ativa.")

    normalized_lines: list[str] = []
    for row in ws.iter_rows(values_only=True):
        cells = ["" if v is None else str(v).strip() for v in row]
        # Trim trailing empty cells
        while cells and cells[-1] == "":
            cells.pop()
        if any(cells):
            normalized_lines.append(" | ".join(cells))
    wb.close()
    return parse_items_from_text("\n".join(normalized_lines))


def parse_uploaded_items(filename: str, content: bytes) -> list[ItemInput]:
    lower = filename.lower()
    if lower.endswith(".xlsx") or lower.endswith(".xlsm"):
        return parse_items_from_xlsx(content)
    if lower.endswith(".csv") or lower.endswith(".txt"):
        return parse_items_from_csv(content)
    raise ValueError("Formato de planilha não suportado. Envie um arquivo .xlsx ou .csv.")
