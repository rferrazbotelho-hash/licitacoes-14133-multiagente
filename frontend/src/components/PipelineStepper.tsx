"use client";

import React, { useEffect, useRef } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Circle,
  Download,
  Loader2,
  Terminal,
  XCircle,
} from "lucide-react";
import type { DocumentArtifact, LogEntry, ProcessState } from "@/lib/types";
import { downloadDocxFile, getDocumentDownloadUrl } from "@/lib/api";

interface PipelineStepperProps {
  processState: ProcessState | null;
  selectedBotId: number;
  onSelectBot: (botId: number) => void;
}

const DEFAULT_BOTS = [
  { bot_id: 1, title: "Documento de Formalização da Demanda (DFD)", legal_basis: "Art. 12, VII e Art. 72, I", filename: "01_DFD.docx" },
  { bot_id: 2, title: "Mapa de Preços e Relatório de Pesquisa (PNCP)", legal_basis: "Art. 23 e IN SEGES/ME nº 65/2021", filename: "02_Mapa_de_Precos_e_Relatorio_Pesquisa.docx" },
  { bot_id: 3, title: "Autuação do Processo Administrativo", legal_basis: "Art. 12, VI e Art. 18", filename: "03_Autuacao_Processo_Administrativo.docx" },
  { bot_id: 4, title: "Estudo Técnico Preliminar (ETP)", legal_basis: "Art. 18, § 1º (Incisos I a XIII)", filename: "04_ETP_Estudo_Tecnico_Preliminar.docx" },
  { bot_id: 5, title: "Mapa de Gerenciamento de Riscos", legal_basis: "Art. 18, X (Matriz Paisagem)", filename: "05_Mapa_Gerenciamento_Riscos.docx" },
  { bot_id: 6, title: "Termo de Referência (TR)", legal_basis: "Art. 6º, XXIII e Art. 40", filename: "06_Termo_de_Referencia.docx" },
  { bot_id: 7, title: "Edital de Licitação Completo", legal_basis: "Art. 25 e LC nº 123/2006", filename: "07_Edital_Licitacao.docx" },
  { bot_id: 8, title: "Minuta do Contrato Administrativo", legal_basis: "Arts. 89 a 95 (Cláusulas Art. 92)", filename: "08_Minuta_Contrato.docx" },
];

export function PipelineStepper({
  processState,
  selectedBotId,
  onSelectBot,
}: PipelineStepperProps) {
  const logEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [processState?.logs.length]);

  const progress = processState?.progress_pct ?? 0;
  const docs: Array<Partial<DocumentArtifact> & { bot_id: number; title: string; legal_basis: string; filename: string }> =
    processState?.documents?.length ? processState.documents : DEFAULT_BOTS;

  const renderStatusIcon = (status?: string) => {
    switch (status) {
      case "running":
        return <Loader2 className="w-4 h-4 text-[#0F233C] animate-spin shrink-0" />;
      case "completed":
        return <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />;
      case "warning":
        return <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />;
      case "error":
        return <XCircle className="w-4 h-4 text-red-600 shrink-0" />;
      default:
        return <Circle className="w-4 h-4 text-slate-300 shrink-0" />;
    }
  };

  const logColor = (level: LogEntry["level"]) => {
    if (level === "success") return "text-emerald-400";
    if (level === "warning") return "text-amber-300";
    if (level === "error") return "text-red-400";
    return "text-slate-200";
  };

  return (
    <section className="rounded-xl bg-white border border-slate-200 shadow-xs overflow-hidden">
      <div className="px-5 py-4 border-b border-slate-200 bg-slate-50/70">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-bold text-slate-900">2. Esteira de 8 Bots Especialistas</h2>
            <p className="text-xs text-slate-500">
              {processState
                ? `Processo nº ${processState.params.numero_processo} — clique em cada peça para visualizar ou baixar`
                : "Pipeline encadeado pronto para execução sequencial com contexto compartilhado"}
            </p>
          </div>
          <span className="font-mono text-xs font-bold text-[#0F233C] tabular-nums">
            {progress}%
          </span>
        </div>

        {/* Progress Bar */}
        <div className="mt-3 h-2 w-full rounded-full bg-slate-200 overflow-hidden">
          <div
            className={`h-full rounded-full transition-all duration-500 ${
              processState?.status === "error"
                ? "bg-red-600"
                : processState?.status === "completed_with_warnings"
                ? "bg-amber-600"
                : "bg-emerald-600"
            }`}
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>

      {/* 8 Bots List */}
      <div className="divide-y divide-slate-100">
        {docs.map((doc) => {
          const isSelected = selectedBotId === doc.bot_id;
          const isReady = doc.status === "completed" || doc.status === "warning";
          return (
            <div
              key={doc.bot_id}
              onClick={() => onSelectBot(doc.bot_id)}
              className={`px-4 py-3 flex items-center justify-between gap-3 transition cursor-pointer ${
                isSelected ? "bg-slate-100/90" : "hover:bg-slate-50"
              }`}
            >
              <div className="flex items-start gap-3 min-w-0">
                <div className="mt-0.5">{renderStatusIcon(doc.status)}</div>
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[10px] font-bold uppercase px-1.5 py-0.5 rounded bg-slate-200/80 text-slate-700">
                      Bot {doc.bot_id}
                    </span>
                    <span className="text-xs font-semibold text-slate-900 truncate">{doc.title}</span>
                  </div>
                  <p className="text-[11px] text-slate-500 mt-0.5 truncate">{doc.legal_basis}</p>
                  {doc.summary && (
                    <p className="text-[11px] text-slate-600 mt-1 line-clamp-1">{doc.summary}</p>
                  )}
                </div>
              </div>

              {processState && isReady && (
                <a
                  href={getDocumentDownloadUrl(processState.process_id, doc.filename)}
                  onClick={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    void downloadDocxFile(processState, doc.bot_id, doc.filename);
                  }}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-[#0F233C] hover:text-white hover:border-[#0F233C] transition shrink-0"
                  title={`Baixar ${doc.filename}`}
                >
                  <Download className="w-3 h-3" />
                  .docx
                </a>
              )}
            </div>
          );
        })}
      </div>

      {/* Live Execution Log Console */}
      {processState && processState.logs.length > 0 && (
        <div className="border-t border-slate-200 bg-[#0B1524] text-slate-200">
          <div className="px-4 py-2 border-b border-slate-800 flex items-center justify-between">
            <div className="flex items-center gap-2 text-[11px] font-semibold text-slate-300">
              <Terminal className="w-3.5 h-3.5 text-emerald-400" />
              Log de Execução em Tempo Real (SSE)
            </div>
            <span className="font-mono text-[10px] text-slate-400">
              {processState.logs.length} evento(s)
            </span>
          </div>
          <div className="max-h-44 overflow-y-auto px-4 py-2.5 font-mono text-[11px] space-y-1">
            {processState.logs.map((entry, idx) => (
              <div key={idx} className="leading-relaxed flex gap-2">
                <span className="text-slate-500 shrink-0">[{entry.timestamp}]</span>
                {entry.bot_id ? (
                  <span className="text-sky-300 shrink-0">[Bot {entry.bot_id}]</span>
                ) : (
                  <span className="text-slate-400 shrink-0">[Core]</span>
                )}
                <span className={logColor(entry.level)}>{entry.message}</span>
              </div>
            ))}
            <div ref={logEndRef} />
          </div>
        </div>
      )}
    </section>
  );
}
