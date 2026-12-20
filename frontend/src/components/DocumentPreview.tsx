"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  Archive,
  CheckCircle2,
  Download,
  ExternalLink,
  FileCheck2,
  FileText,
  FolderArchive,
  PlusCircle,
  Scale,
} from "lucide-react";
import type { DocumentArtifact, PreviewSection, ProcessState } from "@/lib/types";
import {
  downloadDocxFile,
  downloadZipFile,
  formatBRL,
  getAnexoDownloadUrl,
  getBrasaoUrl,
  getDocumentDownloadUrl,
  getZipDownloadUrl,
} from "@/lib/api";

interface DocumentPreviewProps {
  processState: ProcessState | null;
  selectedBotId: number;
  onOpenManualQuote: (itemNum?: number) => void;
}

export function DocumentPreview({
  processState,
  selectedBotId,
  onOpenManualQuote,
}: DocumentPreviewProps) {
  const [activeTab, setActiveTab] = useState<"preview" | "audit">("preview");

  if (!processState) {
    return (
      <section className="rounded-xl bg-white border border-slate-200 shadow-xs p-10 text-center flex flex-col items-center justify-center min-h-[540px]">
        <div className="w-14 h-14 rounded-2xl bg-slate-100 border border-slate-200 flex items-center justify-center mb-4">
          <Scale className="w-7 h-7 text-[#0F233C]" />
        </div>
        <h3 className="text-base font-bold text-slate-900">Prévia A4 Oficial e Auditoria PNCP</h3>
        <p className="text-sm text-slate-500 max-w-md mt-2 leading-relaxed">
          Preencha a Lista de Itens à esquerda (ou clique em <strong>Carregar Exemplo</strong>) e acione{" "}
          <strong>Gerar Processo Completo</strong> para acompanhar os 8 bots elaborando cada peça Word (.docx)
          em padrão A4/ABNT em tempo real.
        </p>
        <div className="mt-6 grid grid-cols-1 sm:grid-cols-3 gap-3 w-full max-w-lg text-left">
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
            <p className="text-[11px] font-bold text-slate-800">Padrão A4 ABNT</p>
            <p className="text-[11px] text-slate-500 mt-0.5">
              Margens 3/3/2/2 cm, Brasão, Paginação X de Y e Paisagem nas matrizes.
            </p>
          </div>
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
            <p className="text-[11px] font-bold text-slate-800">API Real do PNCP</p>
            <p className="text-[11px] text-slate-500 mt-0.5">
              Zero preços inventados. Saneamento CV/IQR e download de PDFs oficiais.
            </p>
          </div>
          <div className="rounded-lg bg-slate-50 border border-slate-200 p-3">
            <p className="text-[11px] font-bold text-slate-800">Pacote .ZIP Completo</p>
            <p className="text-[11px] text-slate-500 mt-0.5">
              Peças 01_DFD.docx a 08_Minuta_Contrato.docx + pasta Anexos_PNCP.
            </p>
          </div>
        </div>
      </section>
    );
  }

  const selectedDoc: DocumentArtifact | undefined = processState.documents.find(
    (d) => d.bot_id === selectedBotId
  );
  const pricing = processState.pricing;
  const brasaoUrl = getBrasaoUrl(processState.profile.brasao_filename);
  const hasPendingPrices = (pricing?.itens_pendentes ?? 0) > 0;

  return (
    <section className="rounded-xl bg-white border border-slate-200 shadow-xs overflow-hidden flex flex-col">
      {/* Top Action Bar */}
      <div className="px-5 py-3.5 border-b border-slate-200 bg-slate-50/80 flex flex-wrap items-center justify-between gap-3">
        <div className="inline-flex rounded-lg bg-slate-200/70 p-0.5">
          <button
            type="button"
            onClick={() => setActiveTab("preview")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
              activeTab === "preview" ? "bg-white text-[#0F233C] shadow-xs" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <FileText className="w-3.5 h-3.5" />
            Prévia A4 — Bot {selectedBotId}
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("audit")}
            className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
              activeTab === "audit" ? "bg-white text-[#0F233C] shadow-xs" : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <FileCheck2 className="w-3.5 h-3.5" />
            Auditoria PNCP ({pricing?.anexos_baixados.length ?? 0} anexos)
            {hasPendingPrices && (
              <span className="ml-1 inline-flex items-center justify-center rounded-full bg-amber-600 text-white text-[10px] px-1.5 font-mono">
                {pricing?.itens_pendentes}
              </span>
            )}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {pricing && (
            <button
              type="button"
              onClick={() => onOpenManualQuote()}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                hasPendingPrices
                  ? "bg-amber-600 text-white hover:bg-amber-700"
                  : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              <PlusCircle className="w-3.5 h-3.5" />
              {hasPendingPrices ? "Inserir Cotação Manual (Fallback)" : "Adicionar Cotação Manual"}
            </button>
          )}

          {selectedDoc && (selectedDoc.status === "completed" || selectedDoc.status === "warning") && (
            <a
              href={getDocumentDownloadUrl(processState.process_id, selectedDoc.filename)}
              onClick={(e) => {
                e.preventDefault();
                void downloadDocxFile(processState, selectedDoc.bot_id, selectedDoc.filename);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-100 transition"
            >
              <Download className="w-3.5 h-3.5" />
              Baixar Peça (.docx)
            </a>
          )}

          {processState.zip_ready && (
            <a
              id="btn-download-zip-completo"
              href={getZipDownloadUrl(processState.process_id)}
              onClick={(e) => {
                e.preventDefault();
                void downloadZipFile(processState);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-700 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800 transition shadow-xs"
            >
              <Archive className="w-3.5 h-3.5" />
              Baixar Pacote Completo (.ZIP)
            </a>
          )}
        </div>
      </div>

      {/* Warning banner if any item awaits manual quotation */}
      {hasPendingPrices && (
        <div className="px-5 py-3 bg-amber-50 border-b border-amber-200 flex flex-wrap items-center justify-between gap-2 text-xs text-amber-900">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-700 shrink-0" />
            <span>
              <strong>Regra Anti-Alucinação:</strong> {pricing?.itens_pendentes} item(ns) sem retorno automático na API do PNCP.
              Nenhum preço foi inventado — adicione cotações manuais auditáveis para consolidar os valores em todas as peças.
            </span>
          </div>
          <button
            type="button"
            onClick={() => onOpenManualQuote()}
            className="font-bold underline hover:text-amber-950 cursor-pointer"
          >
            Cotar agora →
          </button>
        </div>
      )}

      {/* TAB 1: A4 DOCUMENT PREVIEW */}
      {activeTab === "preview" && (
        <div className="p-5 sm:p-7 bg-[#E9EEF4] overflow-y-auto max-h-[820px]">
          {!selectedDoc || selectedDoc.preview_sections.length === 0 ? (
            <div className="a4-sheet mx-auto max-w-[760px] p-12 text-center text-slate-500 text-sm">
              {selectedDoc?.status === "running"
                ? `Bot ${selectedDoc.bot_id} está redigindo "${selectedDoc.title}"...`
                : selectedDoc?.status === "error"
                ? `Erro ao gerar documento: ${selectedDoc.error_message}`
                : "Aguardando execução deste bot na esteira sequencial..."}
            </div>
          ) : (
            <article className="a4-sheet mx-auto max-w-[820px] p-8 sm:p-11 text-[#1A1A1A]">
              {/* Simulated Official Institutional Word Header */}
              <header className="pb-3 mb-6 border-b-2 border-[#2B3A4E] flex items-center gap-4">
                {brasaoUrl && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={brasaoUrl}
                    alt="Brasão Institucional"
                    className="w-14 h-14 object-contain shrink-0"
                  />
                )}
                <div className="flex-1 text-center">
                  <p className="text-xs font-bold uppercase tracking-wide text-[#11223A]">
                    {processState.profile.prefeitura_nome}
                  </p>
                  <p className="text-[11px] font-bold text-slate-800">
                    {processState.profile.secretaria_demandante}
                  </p>
                  <p className="text-[10px] text-slate-500 mt-0.5">
                    CNPJ: {processState.profile.cnpj} | {processState.profile.endereco}
                  </p>
                </div>
              </header>

              {/* Document Sections */}
              <div className="space-y-3 text-[12.5px] leading-relaxed">
                {selectedDoc.preview_sections.map((sec, idx) => (
                  <RenderPreviewSection key={idx} section={sec} />
                ))}
              </div>

              {/* Simulated Official Word Footer */}
              <footer className="mt-10 pt-2.5 border-t border-slate-300 flex items-center justify-between text-[10px] text-slate-500">
                <span>
                  Processo Administrativo nº {processState.params.numero_processo} • Arquivo: {selectedDoc.filename}
                </span>
                <span>Formato A4 ABNT (3/3/2/2 cm) • Página 1 de N</span>
              </footer>
            </article>
          )}
        </div>
      )}

      {/* TAB 2: PNCP PRICING AUDIT & PDF ATTACHMENTS */}
      {activeTab === "audit" && (
        <div className="p-5 space-y-5 overflow-y-auto max-h-[820px]">
          {!pricing ? (
            <p className="text-sm text-slate-500">Aguardando conclusão do Bot 2 (Pesquisa de Preços PNCP)...</p>
          ) : (
            <>
              {/* KPI Strip */}
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <p className="text-[11px] font-semibold text-slate-500">Valor Global Estimado</p>
                  <p className="text-base font-bold font-mono text-[#0F233C] tabular-nums mt-1">
                    {formatBRL(pricing.valor_global_estimado)}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <p className="text-[11px] font-semibold text-slate-500">Cotados PNCP / Manual</p>
                  <p className="text-base font-bold font-mono text-emerald-700 tabular-nums mt-1">
                    {pricing.itens_cotados_pncp} PNCP / {pricing.itens_cotados_manual} Man.
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <p className="text-[11px] font-semibold text-slate-500">Itens Pendentes</p>
                  <p
                    className={`text-base font-bold font-mono tabular-nums mt-1 ${
                      pricing.itens_pendentes > 0 ? "text-amber-700" : "text-emerald-700"
                    }`}
                  >
                    {pricing.itens_pendentes}
                  </p>
                </div>
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <p className="text-[11px] font-semibold text-slate-500">PDFs em /anexos_pncp</p>
                  <p className="text-base font-bold font-mono text-slate-800 tabular-nums mt-1">
                    {pricing.anexos_baixados.length}
                  </p>
                </div>
              </div>

              {/* Per-item statistical breakdown */}
              <div className="space-y-3">
                {pricing.itens.map((it) => (
                  <div key={it.item} className="rounded-lg border border-slate-200 overflow-hidden">
                    <div className="px-4 py-3 bg-slate-50 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <span className="font-mono text-xs font-bold text-[#0F233C] mr-2">
                          ITEM {it.item}
                        </span>
                        <span className="text-xs font-semibold text-slate-900">{it.descricao}</span>
                        <span className="ml-2 text-[11px] text-slate-500 font-mono">
                          ({it.quantidade} {it.unidade})
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        {it.status === "PENDENTE_COTACAO_MANUAL" ? (
                          <button
                            type="button"
                            onClick={() => onOpenManualQuote(it.item)}
                            className="inline-flex items-center gap-1 rounded-md bg-amber-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-amber-700 cursor-pointer"
                          >
                            <PlusCircle className="w-3 h-3" />
                            Cotar Item
                          </button>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 border border-emerald-200 px-2 py-0.5 text-[11px] font-semibold text-emerald-800 font-mono">
                            <CheckCircle2 className="w-3 h-3" />
                            Ref.: {formatBRL(it.preco_unitario_referencia)} | Total: {formatBRL(it.preco_total_estimado)}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="p-3.5 text-xs space-y-2.5">
                      <div className="flex flex-wrap gap-x-5 gap-y-1 text-[11px] text-slate-600">
                        <span><strong>Método:</strong> {it.metodo_escolhido}</span>
                        <span><strong>Amostras válidas:</strong> {it.total_amostras_validas}/{it.total_amostras_brutas}</span>
                        {it.outliers_removidos > 0 && (
                          <span className="text-amber-700"><strong>Outliers expurgados:</strong> {it.outliers_removidos}</span>
                        )}
                        {it.coeficiente_variacao_pct !== null && it.coeficiente_variacao_pct !== undefined && (
                          <span><strong>CV:</strong> {it.coeficiente_variacao_pct.toFixed(2)}%</span>
                        )}
                      </div>

                      {it.cotacoes.length > 0 && (
                        <div className="overflow-x-auto rounded border border-slate-200">
                          <table className="w-full text-[11px]">
                            <thead className="bg-slate-100 text-slate-700">
                              <tr>
                                <th className="px-2.5 py-1.5 text-left">Fonte</th>
                                <th className="px-2.5 py-1.5 text-left">Órgão / Fornecedor</th>
                                <th className="px-2.5 py-1.5 text-center">Data</th>
                                <th className="px-2.5 py-1.5 text-right">Valor Unit.</th>
                                <th className="px-2.5 py-1.5 text-left">Auditoria / Anexo</th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                              {it.cotacoes.map((q, qIdx) => (
                                <tr key={qIdx} className={q.descartado_outlier ? "bg-red-50/50 line-through text-slate-400" : ""}>
                                  <td className="px-2.5 py-1.5 font-mono text-[10px]">
                                    <div>{q.fonte}</div>
                                    {q.numero_controle_pncp && <div className="text-slate-500">{q.numero_controle_pncp}</div>}
                                  </td>
                                  <td className="px-2.5 py-1.5">
                                    <div className="font-medium text-slate-800">{q.orgao_nome}</div>
                                    {q.fornecedor_nome && <div className="text-slate-500">Forn.: {q.fornecedor_nome}</div>}
                                    {q.motivo_descarte && <div className="text-red-600 no-underline">{q.motivo_descarte}</div>}
                                  </td>
                                  <td className="px-2.5 py-1.5 text-center font-mono">{q.data_referencia || "—"}</td>
                                  <td className="px-2.5 py-1.5 text-right font-mono font-semibold">{formatBRL(q.valor_unitario)}</td>
                                  <td className="px-2.5 py-1.5">
                                    <div className="flex flex-col gap-1">
                                      {q.link_auditoria && q.link_auditoria.startsWith("http") ? (
                                        <a
                                          href={q.link_auditoria}
                                          target="_blank"
                                          rel="noreferrer"
                                          className="inline-flex items-center gap-1 text-[#0F233C] hover:underline"
                                        >
                                          Link PNCP <ExternalLink className="w-3 h-3" />
                                        </a>
                                      ) : (
                                        <span className="text-slate-500">{q.link_auditoria || "—"}</span>
                                      )}
                                      {q.anexo_pdf_nome && (
                                        <a
                                          href={getAnexoDownloadUrl(processState.process_id, q.anexo_pdf_nome)}
                                          className="inline-flex items-center gap-1 text-emerald-700 font-semibold hover:underline"
                                        >
                                          <Download className="w-3 h-3" /> {q.anexo_pdf_nome}
                                        </a>
                                      )}
                                    </div>
                                  </td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              {/* Downloaded Attachments Folder Summary */}
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-center gap-2 text-xs font-bold text-slate-800 mb-2">
                  <FolderArchive className="w-4 h-4 text-[#0F233C]" />
                  Pasta /anexos_pncp/ (incluída automaticamente no .ZIP)
                </div>
                {pricing.anexos_baixados.length === 0 ? (
                  <p className="text-xs text-slate-500">
                    Nenhum comprovante PDF baixado ainda. Cotações manuais com PDF anexado ou contratos baixados do PNCP aparecerão aqui.
                  </p>
                ) : (
                  <ul className="space-y-1.5">
                    {pricing.anexos_baixados.map((anx, idx) => (
                      <li key={idx} className="text-xs flex items-center justify-between gap-2 bg-white px-3 py-2 rounded border border-slate-200">
                        <span className="truncate font-mono text-[11px] text-slate-700">
                          Item {anx.item} • {anx.filename}
                        </span>
                        <a
                          href={getAnexoDownloadUrl(processState.process_id, anx.filename)}
                          className="text-[#0F233C] font-semibold hover:underline shrink-0"
                        >
                          Baixar PDF
                        </a>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </>
          )}
        </div>
      )}
    </section>
  );
}

function RenderPreviewSection({ section }: { section: PreviewSection }) {
  switch (section.type) {
    case "doc_title":
      return (
        <div className="text-center pb-3 mb-2">
          <h3 className="text-[14px] font-bold uppercase text-[#11223A] tracking-tight">
            {section.title}
          </h3>
          {section.subtitle && <p className="text-[12px] font-bold text-slate-800 mt-1">{section.subtitle}</p>}
          {section.legal_basis && <p className="text-[11px] italic text-slate-500 mt-0.5">{section.legal_basis}</p>}
        </div>
      );

    case "heading":
      return (
        <h4 className="text-[12.5px] font-bold uppercase text-[#11223A] pt-3 pb-0.5 border-b border-slate-100">
          {section.text}
        </h4>
      );

    case "paragraph":
      return (
        <p className="text-justify leading-[1.45] text-[#1A1A1A]">
          {section.bold_prefix && <strong>{section.bold_prefix}</strong>}
          {section.text}
        </p>
      );

    case "bullets":
      return (
        <ul className="list-disc pl-6 space-y-1 text-justify">
          {(section.items || []).map((it, i) => (
            <li key={i}>{it}</li>
          ))}
        </ul>
      );

    case "callout":
      return (
        <div
          className={`p-3 border text-[11.5px] text-justify ${
            section.alert
              ? "bg-red-50/70 border-red-300 text-red-950"
              : "bg-slate-50 border-slate-300 text-slate-900"
          }`}
        >
          <strong className={section.alert ? "text-red-900" : "text-[#11223A]"}>{section.title}: </strong>
          {section.text}
        </div>
      );

    case "kv_table": {
      const pairs = (section.rows || []) as Array<[string, string]>;
      return (
        <table className="w-full border-collapse border border-slate-400 text-[11px] my-2">
          <tbody>
            {pairs.map(([k, v], i) => (
              <tr key={i}>
                <td className="border border-slate-400 bg-[#E6E6E6] font-bold px-2.5 py-1.5 w-[34%]">{k}</td>
                <td className="border border-slate-400 px-2.5 py-1.5">{v}</td>
              </tr>
            ))}
          </tbody>
        </table>
      );
    }

    case "table": {
      const headers = section.headers || [];
      const rows = (section.rows || []) as string[][];
      return (
        <div className="my-2 overflow-x-auto">
          {section.landscape && (
            <div className="text-[10px] font-mono uppercase tracking-wider text-slate-500 mb-1">
              ↳ Seção automática em A4 Paisagem no arquivo .docx (cabeçalho repetível)
            </div>
          )}
          <table className="w-full border-collapse border border-slate-400 text-[10.5px]">
            <thead>
              <tr className="bg-[#E6E6E6]">
                {headers.map((h, i) => (
                  <th key={i} className="border border-slate-400 px-2 py-1.5 font-bold text-center whitespace-pre-line">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, rIdx) => {
                const isLast = section.highlight_last_row && rIdx === rows.length - 1;
                return (
                  <tr key={rIdx} className={isLast ? "bg-[#E6E6E6] font-bold" : rIdx % 2 === 1 ? "bg-slate-50/70" : ""}>
                    {r.map((cell, cIdx) => (
                      <td key={cIdx} className="border border-slate-400 px-2 py-1 whitespace-pre-line">
                        {cell}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      );
    }

    case "signatures":
      return (
        <div className="pt-6 text-center space-y-6">
          <p className="text-[12px]">{section.location_date}</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-6 pt-4">
            {(section.signers || []).map((s, idx) => (
              <div key={idx} className="text-center">
                <div className="border-t border-slate-700 w-56 mx-auto mb-1" />
                <p className="text-[11.5px] font-bold">{s.name}</p>
                <p className="text-[10.5px] text-slate-600">{s.role}</p>
              </div>
            ))}
          </div>
        </div>
      );

    default:
      return null;
  }
}
