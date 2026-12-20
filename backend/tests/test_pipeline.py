from __future__ import annotations

import asyncio
import io
import zipfile
from pathlib import Path

import pytest
from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml.ns import qn
from PIL import Image

from app.agents.orchestrator import PipelineOrchestrator
from app.docx_builder import OfficialDocxBuilder, format_brl
from app.models import (
    CreateProcessRequest,
    InstitutionalProfile,
    ItemInput,
    ManualQuoteInput,
    PriceQuote,
    QuickParams,
)
from app.parsers import parse_items_from_csv, parse_items_from_text
from app.pncp_client import sanitize_and_calculate_statistics
from app.storage import storage


def test_parse_items_from_text_and_csv():
    raw = """
    Item | Descrição | Unidade | Quantidade
    1 | Papel Sulfite A4 75g/m² caixa com 10 resmas CATMAT 461828 | CX | 50
    2 | Caneta esferográfica azul ponta média 1.0mm | UN | 500
    """
    items = parse_items_from_text(raw)
    assert len(items) == 2
    assert items[0].item == 1
    assert items[0].unidade == "CX"
    assert items[0].quantidade == 50.0
    assert items[0].codigo_catalogo == "461828"
    assert items[1].quantidade == 500.0

    csv_bytes = "Item;Descrição;Unidade;Quantidade\n1;Toner Impressora Laser;UN;12\n".encode("utf-8")
    csv_items = parse_items_from_csv(csv_bytes)
    assert len(csv_items) == 1
    assert csv_items[0].descricao == "Toner Impressora Laser"


def test_statistical_sanitation_outliers_and_method():
    item = ItemInput(item=1, descricao="Papel A4 75g Resma", unidade="RESMA", quantidade=100)
    quotes = [
        PriceQuote(fonte="PNCP_HOMOLOGADO", orgao_nome="Pref A", descricao_encontrada="Papel A4", valor_unitario=24.0),
        PriceQuote(fonte="PNCP_HOMOLOGADO", orgao_nome="Pref B", descricao_encontrada="Papel A4", valor_unitario=25.0),
        PriceQuote(fonte="PNCP_HOMOLOGADO", orgao_nome="Pref C", descricao_encontrada="Papel A4", valor_unitario=26.0),
        PriceQuote(fonte="PNCP_HOMOLOGADO", orgao_nome="Pref D", descricao_encontrada="Papel A4", valor_unitario=25.5),
        PriceQuote(fonte="PNCP_HOMOLOGADO", orgao_nome="Pref Outlier", descricao_encontrada="Papel A4", valor_unitario=180.0),
    ]
    res = sanitize_and_calculate_statistics(item, quotes)
    assert res.outliers_removidos == 1
    assert res.total_amostras_validas == 4
    assert res.coeficiente_variacao_pct is not None and res.coeficiente_variacao_pct <= 25.0
    assert "Média Saneada" in res.metodo_escolhido
    assert res.preco_unitario_referencia == pytest.approx(25.12, abs=0.02)
    assert res.preco_total_estimado == pytest.approx(2512.0, abs=2.0)

    # Anti-hallucination: zero quotes must yield PENDENTE_COTACAO_MANUAL and 0.0
    empty_res = sanitize_and_calculate_statistics(item, [])
    assert empty_res.status == "PENDENTE_COTACAO_MANUAL"
    assert empty_res.preco_unitario_referencia == 0.0
    assert empty_res.preco_total_estimado == 0.0


def test_docx_builder_a4_margins_landscape_and_tblheader(tmp_path: Path):
    # Create a tiny valid PNG coat of arms
    brasao = tmp_path / "brasao.png"
    Image.new("RGB", (120, 120), color=(20, 50, 90)).save(brasao)

    profile = InstitutionalProfile(
        prefeitura_nome="Prefeitura Municipal de Teste A4",
        cnpj="12.345.678/0001-99",
        endereco="Av. Principal, 500 — Centro",
        municipio_uf="Teste/SP",
    )
    builder = OfficialDocxBuilder(profile=profile, process_number="042/2026", brasao_path=brasao)
    builder.add_document_title("Teste A4 ABNT", "Subtítulo", "Art. 23")
    builder.add_paragraph("Parágrafo justificado com espaçamento 1,15.")
    builder.begin_landscape_section()
    builder.add_table(
        headers=["Col 1", "Col 2", "Col 3"],
        rows=[["A", "B", "C"], ["D", "E", "F"]],
    )
    builder.end_landscape_section()
    builder.add_signature_block([("João Silva", "Secretário Municipal")])

    out = tmp_path / "teste_oficial.docx"
    builder.save(out)
    assert out.exists() and out.stat().st_size > 2000

    doc = Document(str(out))
    assert len(doc.sections) == 3
    assert doc.sections[0].orientation == WD_ORIENT.PORTRAIT
    assert doc.sections[1].orientation == WD_ORIENT.LANDSCAPE
    assert doc.sections[2].orientation == WD_ORIENT.PORTRAIT

    # Check A4 dimensions (~21.0 x 29.7 cm) and ABNT margins (3, 3, 2, 2 cm)
    assert round(doc.sections[0].page_width.cm, 1) == 21.0
    assert round(doc.sections[0].page_height.cm, 1) == 29.7
    assert round(doc.sections[0].top_margin.cm, 1) == 3.0
    assert round(doc.sections[0].left_margin.cm, 1) == 3.0
    assert round(doc.sections[0].bottom_margin.cm, 1) == 2.0
    assert round(doc.sections[0].right_margin.cm, 1) == 2.0

    # Check tblHeader on data table
    data_table = doc.tables[0]
    tr_pr = data_table.rows[0]._tr.find(qn("w:trPr"))
    assert tr_pr is not None
    assert tr_pr.find(qn("w:tblHeader")) is not None

    # Check PAGE / NUMPAGES fields in footer XML
    footer_xml = doc.sections[0].footer._element.xml
    assert "PAGE" in footer_xml and "NUMPAGES" in footer_xml


@pytest.mark.asyncio
async def test_full_8_bot_pipeline_and_zip_export(monkeypatch):
    # Prevent live network delay in unit test by returning empty PNCP quotes and supplying 2 manual quotes
    from app import pncp_client

    async def fake_search(self, client, item, alerts):
        return []

    monkeypatch.setattr(pncp_client.PNCPClient, "_search_pncp_keyword", fake_search)

    orch = PipelineOrchestrator()
    req = CreateProcessRequest(
        items=[
            ItemInput(item=1, descricao="Papel Sulfite A4 75g Resma 500 folhas", unidade="RESMA", quantidade=100),
            ItemInput(item=2, descricao="Caneta Esferográfica Azul 1.0mm", unidade="UN", quantidade=250),
        ],
        params=QuickParams(numero_processo="099/2026", modalidade="Pregão Eletrônico"),
        manual_quotes=[
            ManualQuoteInput(item_numero=1, fornecedor_nome="Papelaria Alpha Ltda", valor_unitario=26.50),
            ManualQuoteInput(item_numero=1, fornecedor_nome="Distribuidora Beta ME", valor_unitario=27.50),
            ManualQuoteInput(item_numero=2, fornecedor_nome="Papelaria Alpha Ltda", valor_unitario=1.80),
        ],
    )
    state = orch.create_and_start_process(req)
    task = orch._running_tasks[state.process_id]
    await task

    assert state.status in {"completed", "completed_with_warnings"}
    assert state.progress_pct == 100
    assert len(state.documents) == 8
    assert state.pricing is not None
    assert state.pricing.valor_global_estimado == pytest.approx(100 * 27.0 + 250 * 1.80, abs=0.1)
    assert state.zip_ready and state.zip_filename

    zip_path = storage.get_process_dir(state.process_id) / state.zip_filename
    assert zip_path.exists()
    with zipfile.ZipFile(zip_path, "r") as zf:
        names = zf.namelist()
        assert "01_DFD.docx" in names
        assert "02_Mapa_de_Precos_e_Relatorio_Pesquisa.docx" in names
        assert "03_Autuacao_Processo_Administrativo.docx" in names
        assert "04_ETP_Estudo_Tecnico_Preliminar.docx" in names
        assert "05_Mapa_Gerenciamento_Riscos.docx" in names
        assert "06_Termo_de_Referencia.docx" in names
        assert "07_Edital_Licitacao.docx" in names
        assert "08_Minuta_Contrato.docx" in names
        assert any(n.startswith("Anexos_PNCP/") for n in names)

    # Cleanup test artifact directory
    storage.delete_process(state.process_id)
