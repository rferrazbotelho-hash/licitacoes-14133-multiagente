from __future__ import annotations

import asyncio
import json
import re
import uuid
import zipfile
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator, Optional

from app.agents.base import BaseSpecialistBot, infer_object_summary
from app.agents.bot1_dfd import Bot1DFD
from app.agents.bot2_precos import Bot2PesquisaPrecos
from app.agents.bot3_autuacao import Bot3Autuacao
from app.agents.bot4_etp import Bot4ETP
from app.agents.bot5_riscos import Bot5MapaRiscos
from app.agents.bot6_tr import Bot6TermoReferencia
from app.agents.bot7_edital import Bot7Edital
from app.agents.bot8_contrato import Bot8MinutaContrato
from app.models import (
    AgentStatus,
    CreateProcessRequest,
    DocumentArtifact,
    LogEntry,
    ManualQuoteInput,
    PriceQuote,
    PricingSummary,
    ProcessState,
)
from app.pncp_client import sanitize_and_calculate_statistics
from app.storage import storage


ALL_BOTS: list[BaseSpecialistBot] = [
    Bot1DFD(),
    Bot2PesquisaPrecos(),
    Bot3Autuacao(),
    Bot4ETP(),
    Bot5MapaRiscos(),
    Bot6TermoReferencia(),
    Bot7Edital(),
    Bot8MinutaContrato(),
]


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _now_time() -> str:
    return datetime.now().strftime("%H:%M:%S")


class PipelineOrchestrator:
    """
    Orquestrador sequencial dos 8 bots especialistas com compartilhamento de estado,
    transmissão SSE em tempo real, empacotamento ZIP e recálculo via fallback manual.
    """

    def __init__(self) -> None:
        self._active_states: dict[str, ProcessState] = {}
        self._subscribers: dict[str, list[asyncio.Queue]] = {}
        self._running_tasks: dict[str, asyncio.Task] = {}

    def get_state(self, process_id: str) -> Optional[ProcessState]:
        if process_id in self._active_states:
            return self._active_states[process_id]
        loaded = storage.load_process_state(process_id)
        if loaded:
            self._active_states[process_id] = loaded
        return loaded

    def _emit_event(self, process_id: str, event_type: str, payload: dict) -> None:
        queues = self._subscribers.get(process_id, [])
        message = json.dumps({"event": event_type, "data": payload}, ensure_ascii=False)
        for q in queues:
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                pass

    def _append_log(self, state: ProcessState, level: str, message: str, bot_id: Optional[int] = None) -> None:
        entry = LogEntry(
            timestamp=_now_time(),
            bot_id=bot_id,
            level=level,
            message=message,
        )
        state.logs.append(entry)
        state.updated_at = _now_iso()
        self._emit_event(state.process_id, "log", entry.model_dump())

    def _build_zip_bundle(self, state: ProcessState) -> str:
        pdir = storage.get_process_dir(state.process_id)
        anexos_dir = storage.get_anexos_dir(state.process_id)
        safe_num = re.sub(r"[^0-9A-Za-z_-]+", "_", state.params.numero_processo)
        zip_name = f"Processo_Licitatorio_{safe_num}.zip"
        zip_path = pdir / zip_name

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            # Add all 8 numbered Word documents
            for doc in state.documents:
                doc_file = pdir / doc.filename
                if doc_file.exists():
                    zf.write(doc_file, arcname=doc.filename)

            # Add Anexos_PNCP folder (always include README if empty so folder is visible)
            anexos_files = [f for f in anexos_dir.iterdir() if f.is_file()]
            if anexos_files:
                for af in sorted(anexos_files):
                    zf.write(af, arcname=f"Anexos_PNCP/{af.name}")
            else:
                zf.writestr(
                    "Anexos_PNCP/LEIA_ME.txt",
                    "Pasta destinada aos comprovantes em PDF baixados do PNCP ou anexados manualmente "
                    "na pesquisa de preços (Art. 23 da Lei nº 14.133/2021).\n",
                )

        state.zip_filename = zip_name
        state.zip_ready = True
        return zip_name

    def create_and_start_process(self, req: CreateProcessRequest) -> ProcessState:
        state = self._init_process_state(req)
        task = asyncio.create_task(self._execute_pipeline(state, manual_quotes=req.manual_quotes))
        self._running_tasks[state.process_id] = task
        return state

    async def create_and_run_process_sync(self, req: CreateProcessRequest) -> ProcessState:
        """Executes all 8 bots inline before returning — ideal for Vercel Serverless Functions."""
        state = self._init_process_state(req)
        await self._execute_pipeline(state, manual_quotes=req.manual_quotes)
        return state

    def _init_process_state(self, req: CreateProcessRequest) -> ProcessState:
        profile = req.profile or storage.get_default_profile()
        # Ensure persisted brasão is kept if omitted in request
        if not profile.brasao_filename:
            stored = storage.get_default_profile()
            profile.brasao_filename = stored.brasao_filename

        process_id = f"proc_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        now = _now_iso()

        docs = [
            DocumentArtifact(
                bot_id=b.bot_id,
                bot_key=b.bot_key,
                title=b.title,
                legal_basis=b.legal_basis,
                filename=b.filename,
                status=AgentStatus.PENDING,
            )
            for b in ALL_BOTS
        ]

        state = ProcessState(
            process_id=process_id,
            created_at=now,
            updated_at=now,
            status="running",
            current_bot=0,
            progress_pct=0,
            profile=profile,
            params=req.params,
            items=req.items,
            documents=docs,
        )
        state.objeto_consolidado = infer_object_summary(state)
        self._active_states[process_id] = state
        storage.save_process_state(state)
        return state

    async def rebuild_single_docx_on_demand(self, state: ProcessState, bot_id: int) -> Path:
        """Rebuilds a single bot .docx from state on cold serverless instances."""
        bot = next((b for b in ALL_BOTS if b.bot_id == bot_id), None)
        if not bot:
            raise ValueError(f"Bot {bot_id} inválido.")
        if not state.objeto_consolidado:
            state.objeto_consolidado = infer_object_summary(state)
        noop = lambda _lvl, _msg: None
        if isinstance(bot, Bot2PesquisaPrecos):
            await bot.run(state, noop, existing_pricing=state.pricing)
        else:
            await bot.run(state, noop)
        return bot.output_path(state)

    async def rebuild_zip_on_demand(self, state: ProcessState) -> tuple[Path, str]:
        """Rebuilds all 8 .docx files and the full .zip bundle on cold serverless instances."""
        if not state.objeto_consolidado:
            state.objeto_consolidado = infer_object_summary(state)
        noop = lambda _lvl, _msg: None
        for bot in ALL_BOTS:
            if isinstance(bot, Bot2PesquisaPrecos):
                await bot.run(state, noop, existing_pricing=state.pricing)
            else:
                await bot.run(state, noop)
        zip_name = self._build_zip_bundle(state)
        return storage.get_process_dir(state.process_id) / zip_name, zip_name

    async def _execute_pipeline(
        self,
        state: ProcessState,
        manual_quotes: Optional[list[ManualQuoteInput]] = None,
        start_from_bot: int = 1,
        existing_pricing: Optional[PricingSummary] = None,
    ) -> None:
        has_warnings = False
        try:
            self._append_log(
                state,
                "info",
                f"Iniciando esteira multiagente — Processo nº {state.params.numero_processo} ({len(state.items)} item(ns)).",
            )
            self._emit_event(state.process_id, "state", state.model_dump())

            for bot in ALL_BOTS:
                if bot.bot_id < start_from_bot:
                    continue

                doc = next(d for d in state.documents if d.bot_id == bot.bot_id)
                doc.status = AgentStatus.RUNNING
                doc.started_at = _now_time()
                doc.error_message = None
                state.current_bot = bot.bot_id
                state.progress_pct = int(((bot.bot_id - 1) / len(ALL_BOTS)) * 100)
                storage.save_process_state(state)
                self._emit_event(state.process_id, "state", state.model_dump())

                def _bot_log(level: str, msg: str, _bid: int = bot.bot_id) -> None:
                    self._append_log(state, level, msg, bot_id=_bid)

                if isinstance(bot, Bot2PesquisaPrecos):
                    preview, summary, warnings = await bot.run(
                        state,
                        _bot_log,
                        manual_quotes=manual_quotes,
                        existing_pricing=existing_pricing,
                    )
                else:
                    preview, summary, warnings = await bot.run(state, _bot_log)

                doc.preview_sections = preview
                doc.summary = summary
                doc.warnings = warnings
                doc.finished_at = _now_time()
                doc.status = AgentStatus.WARNING if warnings else AgentStatus.COMPLETED
                if warnings:
                    has_warnings = True

                state.progress_pct = int((bot.bot_id / len(ALL_BOTS)) * 100)
                state.updated_at = _now_iso()
                storage.save_process_state(state)
                self._emit_event(state.process_id, "state", state.model_dump())

            # Package final ZIP
            self._append_log(state, "info", "Empacotando os 8 documentos Word (.docx) + pasta Anexos_PNCP em arquivo .zip...")
            zip_name = self._build_zip_bundle(state)
            state.status = "completed_with_warnings" if has_warnings else "completed"
            state.progress_pct = 100
            state.updated_at = _now_iso()
            self._append_log(
                state,
                "success",
                f"Esteira concluída com êxito! Pacote completo pronto para download: {zip_name}.",
            )
            storage.save_process_state(state)
            self._emit_event(state.process_id, "state", state.model_dump())
            self._emit_event(state.process_id, "done", {"status": state.status, "zip_filename": zip_name})

        except Exception as exc:
            state.status = "error"
            state.updated_at = _now_iso()
            if state.current_bot:
                cur_doc = next((d for d in state.documents if d.bot_id == state.current_bot), None)
                if cur_doc:
                    cur_doc.status = AgentStatus.ERROR
                    cur_doc.error_message = str(exc)
            self._append_log(state, "error", f"Erro crítico na esteira (Bot {state.current_bot}): {exc}", bot_id=state.current_bot)
            storage.save_process_state(state)
            self._emit_event(state.process_id, "state", state.model_dump())
            self._emit_event(state.process_id, "done", {"status": "error", "error": str(exc)})

    async def apply_manual_quotes_and_regenerate(
        self,
        process_id: str,
        quotes_to_add: list[ManualQuoteInput],
        uploaded_pdf: Optional[tuple[str, bytes]] = None,
    ) -> ProcessState:
        """
        Aplica cotações manuais auditáveis (fallback anti-alucinação), recalcula o saneamento
        estatístico e regenera automaticamente as peças 02 a 08 e o pacote .zip.
        """
        state = self.get_state(process_id)
        if not state:
            raise ValueError("Processo não encontrado.")

        anexos_dir = storage.get_anexos_dir(process_id)
        saved_pdf_local: Optional[str] = None
        saved_pdf_name: Optional[str] = None
        if uploaded_pdf:
            orig_name, content = uploaded_pdf
            safe_name = re.sub(r"[^a-zA-Z0-9._-]+", "_", orig_name)
            if not safe_name.lower().endswith(".pdf"):
                safe_name += ".pdf"
            saved_pdf_name = f"Manual_{datetime.now().strftime('%H%M%S')}_{safe_name}"
            target = anexos_dir / saved_pdf_name
            target.write_bytes(content)
            saved_pdf_local = str(target)

        if state.pricing is None:
            raise ValueError("Pesquisa de preços ainda não executada para este processo.")

        # Map existing quotes per item and append new manual quotes
        by_item_quotes: dict[int, list[PriceQuote]] = {
            r.item: list(r.cotacoes) for r in state.pricing.itens
        }
        for mq in quotes_to_add:
            by_item_quotes.setdefault(mq.item_numero, []).append(
                PriceQuote(
                    fonte="COTACAO_MANUAL",
                    orgao_nome=mq.orgao_ou_fonte,
                    fornecedor_nome=mq.fornecedor_nome,
                    fornecedor_cnpj=mq.fornecedor_cnpj,
                    descricao_encontrada=mq.observacao or "Cotação manual auditável inserida pelo usuário",
                    valor_unitario=round(mq.valor_unitario, 2),
                    data_referencia=mq.data_referencia,
                    link_auditoria=mq.link_auditoria or "Orçamento físico/digital anexado",
                    anexo_pdf_local=saved_pdf_local,
                    anexo_pdf_nome=saved_pdf_name,
                )
            )

        recalculated_items = []
        attachments = list(state.pricing.anexos_baixados)
        if saved_pdf_name and quotes_to_add:
            attachments.append(
                {
                    "item": quotes_to_add[0].item_numero,
                    "filename": saved_pdf_name,
                    "local_path": saved_pdf_local,
                    "orgao": quotes_to_add[0].fornecedor_nome,
                    "numero_controle_pncp": "COMPROVANTE_MANUAL",
                    "link_auditoria": quotes_to_add[0].link_auditoria or "Anexo manual",
                }
            )

        for item in state.items:
            recalculated_items.append(
                sanitize_and_calculate_statistics(item, by_item_quotes.get(item.item, []))
            )

        new_pricing = PricingSummary(
            itens=recalculated_items,
            valor_global_estimado=round(sum(r.preco_total_estimado for r in recalculated_items), 2),
            itens_cotados_pncp=sum(1 for r in recalculated_items if r.status in {"COTADO_PNCP", "COTADO_MISTO"}),
            itens_cotados_manual=sum(1 for r in recalculated_items if r.status == "COTADO_MANUAL"),
            itens_pendentes=sum(1 for r in recalculated_items if r.status == "PENDENTE_COTACAO_MANUAL"),
            anexos_baixados=attachments,
            alertas_pncp=state.pricing.alertas_pncp,
            data_pesquisa=datetime.now().strftime("%d/%m/%Y %H:%M"),
        )

        state.pricing = new_pricing
        state.status = "running"
        state.zip_ready = False
        self._append_log(
            state,
            "info",
            f"Aplicadas {len(quotes_to_add)} cotação(ões) manual(is). Recalculando saneamento e regenerando Peças 02 a 08...",
            bot_id=2,
        )
        await self._execute_pipeline(state, start_from_bot=2, existing_pricing=new_pricing)
        return state

    async def subscribe_sse(self, process_id: str) -> AsyncGenerator[str, None]:
        queue: asyncio.Queue = asyncio.Queue(maxsize=200)
        self._subscribers.setdefault(process_id, []).append(queue)
        try:
            # Immediately push current snapshot
            state = self.get_state(process_id)
            if state:
                snapshot = json.dumps({"event": "state", "data": state.model_dump()}, ensure_ascii=False)
                yield f"data: {snapshot}\n\n"
                if state.status in {"completed", "completed_with_warnings", "error"}:
                    done_msg = json.dumps(
                        {"event": "done", "data": {"status": state.status, "zip_filename": state.zip_filename}},
                        ensure_ascii=False,
                    )
                    yield f"data: {done_msg}\n\n"
                    return

            while True:
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"data: {msg}\n\n"
                    parsed = json.loads(msg)
                    if parsed.get("event") == "done":
                        break
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            subs = self._subscribers.get(process_id, [])
            if queue in subs:
                subs.remove(queue)


orchestrator = PipelineOrchestrator()
