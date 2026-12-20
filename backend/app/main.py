from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from app.agents.orchestrator import orchestrator
from app.config import settings
from app.models import (
    CreateProcessRequest,
    InstitutionalProfile,
    ItemInput,
    ManualQuoteInput,
    ProcessState,
)
from app.parsers import parse_items_from_text, parse_uploaded_items
from app.storage import storage

app = FastAPI(
    title="Sistema Multiagente de Automação de Licitações — Lei nº 14.133/2021",
    description=(
        "Orquestrador multiagente de 8 bots especialistas integrados à API Pública do PNCP "
        "com geração padronizada de peças oficiais em Word (.docx) A4 ABNT e pacote .zip."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$|^https://.*\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ParseTextRequest(BaseModel):
    raw_text: str


# ==============================================================================
# Saúde & Status
# ==============================================================================
@app.get("/api/health")
async def health_check() -> dict:
    return {
        "status": "ok",
        "service": "licitacoes-14133-multiagent",
        "llm_provider": settings.llm_provider,
        "pncp_base_url": settings.pncp_consulta_base_url,
    }


# ==============================================================================
# Cadastro Institucional (Perfil Padrão + Brasão)
# ==============================================================================
@app.get("/api/profile", response_model=InstitutionalProfile)
async def get_profile() -> InstitutionalProfile:
    return storage.get_default_profile()


@app.put("/api/profile", response_model=InstitutionalProfile)
async def update_profile(profile: InstitutionalProfile) -> InstitutionalProfile:
    # Preserve existing brasão filename if not sent
    existing = storage.get_default_profile()
    if not profile.brasao_filename and existing.brasao_filename:
        profile.brasao_filename = existing.brasao_filename
    return storage.save_default_profile(profile)


@app.post("/api/profile/brasao")
async def upload_brasao(file: UploadFile = File(...)) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Arquivo de brasão não informado.")
    content = await file.read()
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="O brasão deve ter no máximo 5 MB.")
    try:
        saved_name = storage.save_brasao(file.filename, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"brasao_filename": saved_name, "url": f"/api/profile/brasao/image?v={saved_name}"}


@app.get("/api/profile/brasao/image")
async def get_brasao_image():
    path = storage.get_brasao_path()
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="Brasão institucional não cadastrado.")
    media = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return FileResponse(path, media_type=media)


# ==============================================================================
# Interpretação de Lista de Itens (Texto Livre / XLSX / CSV)
# ==============================================================================
@app.post("/api/items/parse-text", response_model=list[ItemInput])
async def parse_text_endpoint(req: ParseTextRequest) -> list[ItemInput]:
    try:
        return parse_items_from_text(req.raw_text)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/items/upload", response_model=list[ItemInput])
async def upload_items_spreadsheet(file: UploadFile = File(...)) -> list[ItemInput]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Nenhum arquivo enviado.")
    content = await file.read()
    try:
        return parse_uploaded_items(file.filename, content)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Erro ao ler planilha: {exc}") from exc


# ==============================================================================
# Orquestração Multiagente (Processos Licitatórios)
# ==============================================================================
@app.get("/api/processes")
async def list_processes() -> list[dict]:
    return storage.list_processes()


@app.post("/api/processes", response_model=ProcessState)
async def create_process(req: CreateProcessRequest) -> ProcessState:
    if not req.items:
        raise HTTPException(status_code=400, detail="Informe pelo menos 1 item na lista de compras.")
    if settings.is_serverless:
        return await orchestrator.create_and_run_process_sync(req)
    return orchestrator.create_and_start_process(req)


@app.get("/api/processes/{process_id}", response_model=ProcessState)
async def get_process(process_id: str) -> ProcessState:
    state = orchestrator.get_state(process_id)
    if not state:
        raise HTTPException(status_code=404, detail="Processo licitatório não encontrado.")
    return state


@app.get("/api/processes/{process_id}/stream")
async def stream_process(process_id: str):
    state = orchestrator.get_state(process_id)
    if not state:
        raise HTTPException(status_code=404, detail="Processo licitatório não encontrado.")
    return StreamingResponse(
        orchestrator.subscribe_sse(process_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/processes/{process_id}/manual-quotes", response_model=ProcessState)
async def add_manual_quotes(
    process_id: str,
    quotes_json: str = Form(...),
    comprovante_pdf: Optional[UploadFile] = File(default=None),
    state_json: Optional[str] = Form(default=None),
) -> ProcessState:
    """
    Fallback explícito Anti-Alucinação: permite inserir cotações manuais auditáveis
    (com PDF comprobatório opcional) e regenera automaticamente as Peças 02 a 08 + ZIP.
    """
    try:
        raw_list = json.loads(quotes_json)
        parsed_quotes = [ManualQuoteInput(**q) for q in raw_list]
        if not parsed_quotes:
            raise ValueError("Nenhuma cotação manual informada.")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Dados de cotação inválidos: {exc}") from exc

    # Rehydrate process state on stateless serverless cold starts if provided
    if orchestrator.get_state(process_id) is None and state_json:
        try:
            rehydrated = ProcessState(**json.loads(state_json))
            orchestrator._active_states[process_id] = rehydrated
            storage.save_process_state(rehydrated)
        except Exception:
            pass

    uploaded_tuple: Optional[tuple[str, bytes]] = None
    if comprovante_pdf and comprovante_pdf.filename:
        pdf_bytes = await comprovante_pdf.read()
        uploaded_tuple = (comprovante_pdf.filename, pdf_bytes)

    try:
        return await orchestrator.apply_manual_quotes_and_regenerate(
            process_id=process_id,
            quotes_to_add=parsed_quotes,
            uploaded_pdf=uploaded_tuple,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


class ManualQuotesJsonRequest(BaseModel):
    quotes: list[ManualQuoteInput]
    comprovante_pdf_filename: Optional[str] = None
    comprovante_pdf_base64: Optional[str] = None
    state_snapshot: Optional[ProcessState] = None


@app.post("/api/processes/{process_id}/manual-quotes-json", response_model=ProcessState)
async def add_manual_quotes_json(
    process_id: str,
    req: ManualQuotesJsonRequest,
) -> ProcessState:
    """Endpoint JSON equivalente para cotações manuais (evita bloqueios de multipart em proxies)."""
    import base64

    if not req.quotes:
        raise HTTPException(status_code=400, detail="Nenhuma cotação manual informada.")

    if orchestrator.get_state(process_id) is None and req.state_snapshot is not None:
        orchestrator._active_states[process_id] = req.state_snapshot
        storage.save_process_state(req.state_snapshot)

    uploaded_tuple: Optional[tuple[str, bytes]] = None
    if req.comprovante_pdf_filename and req.comprovante_pdf_base64:
        try:
            pdf_bytes = base64.b64decode(req.comprovante_pdf_base64)
            uploaded_tuple = (req.comprovante_pdf_filename, pdf_bytes)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"PDF base64 inválido: {exc}") from exc

    try:
        return await orchestrator.apply_manual_quotes_and_regenerate(
            process_id=process_id,
            quotes_to_add=req.quotes,
            uploaded_pdf=uploaded_tuple,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# ==============================================================================
# Downloads: Peça Individual (.docx), Comprovante PNCP (.pdf) e Pacote (.zip)
# ==============================================================================
@app.get("/api/processes/{process_id}/documents/{filename}")
async def download_document(process_id: str, filename: str):
    safe_name = Path(filename).name
    doc_path = storage.get_process_dir(process_id) / safe_name
    if not doc_path.exists():
        raise HTTPException(status_code=404, detail="Documento não encontrado.")
    return FileResponse(
        path=doc_path,
        filename=safe_name,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@app.get("/api/processes/{process_id}/anexos/{filename}")
async def download_anexo_pncp(process_id: str, filename: str):
    safe_name = Path(filename).name
    file_path = storage.get_anexos_dir(process_id) / safe_name
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Anexo PNCP não encontrado.")
    return FileResponse(
        path=file_path,
        filename=safe_name,
        media_type="application/pdf",
    )


@app.get("/api/processes/{process_id}/zip")
async def download_zip(process_id: str):
    state = orchestrator.get_state(process_id)
    if not state or not state.zip_filename:
        raise HTTPException(status_code=404, detail="Pacote ZIP ainda não disponível.")
    zip_path = storage.get_process_dir(process_id) / Path(state.zip_filename).name
    if not zip_path.exists():
        raise HTTPException(status_code=404, detail="Arquivo ZIP não localizado no disco.")
    return FileResponse(
        path=zip_path,
        filename=state.zip_filename,
        media_type="application/zip",
    )


@app.post("/api/export/docx/{bot_id}")
async def export_docx_stateless(bot_id: int, state: ProcessState):
    """Regenera sob demanda o .docx da peça solicitada (suporte stateless para Vercel)."""
    try:
        doc_path = await orchestrator.rebuild_single_docx_on_demand(state, bot_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return FileResponse(
        path=doc_path,
        filename=doc_path.name,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


@app.post("/api/export/zip")
async def export_zip_stateless(state: ProcessState):
    """Regenera sob demanda o pacote completo .zip com os 8 .docx (suporte stateless para Vercel)."""
    zip_path, zip_name = await orchestrator.rebuild_zip_on_demand(state)
    return FileResponse(
        path=zip_path,
        filename=zip_name,
        media_type="application/zip",
    )
