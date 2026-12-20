"use client";

import React, { useState } from "react";
import { AlertTriangle, FileUp, Plus, RefreshCw, ShieldAlert, Trash2, X } from "lucide-react";
import type { ManualQuoteInput, ProcessState } from "@/lib/types";
import { submitManualQuotes } from "@/lib/api";

interface ManualQuoteModalProps {
  open: boolean;
  processState: ProcessState;
  defaultItemNumber?: number;
  onClose: () => void;
  onUpdated: (newState: ProcessState) => void;
}

export function ManualQuoteModal({
  open,
  processState,
  defaultItemNumber,
  onClose,
  onUpdated,
}: ManualQuoteModalProps) {
  const firstPending =
    processState.pricing?.itens.find((i) => i.status === "PENDENTE_COTACAO_MANUAL")?.item ??
    processState.items[0]?.item ??
    1;

  const [quotes, setQuotes] = useState<ManualQuoteInput[]>([
    {
      item_numero: defaultItemNumber ?? firstPending,
      fornecedor_nome: "",
      fornecedor_cnpj: "",
      orgao_ou_fonte: "Cotação Direta com Fornecedor (Art. 23, § 1º, IV)",
      valor_unitario: 0,
      data_referencia: new Date().toISOString().slice(0, 10),
      link_auditoria: "",
      observacao: "",
    },
  ]);
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  React.useEffect(() => {
    if (open) {
      const targetItem = defaultItemNumber ?? firstPending;
      setQuotes([
        {
          item_numero: targetItem,
          fornecedor_nome: "",
          fornecedor_cnpj: "",
          orgao_ou_fonte: "Cotação Direta com Fornecedor (Art. 23, § 1º, IV)",
          valor_unitario: 0,
          data_referencia: new Date().toISOString().slice(0, 10),
          link_auditoria: "",
          observacao: "",
        },
      ]);
      setPdfFile(null);
      setError(null);
    }
  }, [open, defaultItemNumber, firstPending]);

  if (!open) return null;

  const updateRow = (idx: number, field: keyof ManualQuoteInput, val: string | number) => {
    setQuotes((prev) => prev.map((q, i) => (i === idx ? { ...q, [field]: val } : q)));
  };

  const addRow = () => {
    setQuotes((prev) => [
      ...prev,
      {
        item_numero: defaultItemNumber ?? firstPending,
        fornecedor_nome: "",
        fornecedor_cnpj: "",
        orgao_ou_fonte: "Cotação Direta com Fornecedor (Art. 23, § 1º, IV)",
        valor_unitario: 0,
        data_referencia: new Date().toISOString().slice(0, 10),
        link_auditoria: "",
        observacao: "",
      },
    ]);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const valid = quotes.filter((q) => q.fornecedor_nome.trim().length >= 2 && q.valor_unitario > 0);
    if (!valid.length) {
      setError("Informe pelo menos uma cotação com fornecedor e valor unitário maior que zero.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const updated = await submitManualQuotes(processState.process_id, valid, pdfFile, processState);
      onUpdated(updated);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao aplicar cotações manuais.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 backdrop-blur-[2px] p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="w-full max-w-3xl rounded-xl bg-white shadow-2xl border border-slate-200 overflow-hidden max-h-[90vh] flex flex-col">
        <div className="flex items-center justify-between px-6 py-4 bg-amber-900 text-white">
          <div className="flex items-center gap-3">
            <ShieldAlert className="w-5 h-5 text-amber-200" />
            <div>
              <h2 className="text-base font-semibold">Fallback Anti-Alucinação — Inserção de Cotação Manual</h2>
              <p className="text-xs text-amber-100/90">
                Art. 23, § 1º, Lei nº 14.133/2021 — Ao salvar, o sistema recalcula o saneamento e regenera as Peças 02 a 08 + ZIP
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-amber-100 hover:bg-white/10 transition cursor-pointer"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="overflow-y-auto p-6 space-y-4">
          <div className="rounded-lg bg-amber-50 border border-amber-200 p-3.5 text-xs text-amber-900 flex gap-2.5">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-amber-700" />
            <p>
              <strong>Regra Anti-Alucinação:</strong> Este sistema nunca inventa preços ou fornecedores.
              Insira abaixo cotações reais obtidas via pesquisa direta, contratações similares ou portais oficiais
              (e opcionalmente anexe o PDF do orçamento para inclusão automática na pasta <code className="font-mono">Anexos_PNCP/</code>).
            </p>
          </div>

          {error && (
            <div className="rounded-lg bg-red-50 border border-red-200 px-3.5 py-2.5 text-xs text-red-800">
              {error}
            </div>
          )}

          <div className="space-y-3">
            {quotes.map((q, idx) => (
              <div key={idx} className="rounded-lg border border-slate-200 bg-slate-50/70 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-700">Cotação #{idx + 1}</span>
                  {quotes.length > 1 && (
                    <button
                      type="button"
                      onClick={() => setQuotes((prev) => prev.filter((_, i) => i !== idx))}
                      className="text-xs text-red-600 hover:underline inline-flex items-center gap-1 cursor-pointer"
                    >
                      <Trash2 className="w-3 h-3" />
                      Remover
                    </button>
                  )}
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="sm:col-span-2">
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">Item da Licitação</label>
                    <select
                      value={q.item_numero}
                      onChange={(e) => updateRow(idx, "item_numero", Number(e.target.value))}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs focus:outline-none focus:border-[#0F233C]"
                    >
                      {processState.items.map((it) => (
                        <option key={it.item} value={it.item}>
                          Item {it.item} — {it.descricao.slice(0, 75)} ({it.unidade})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">Valor Unitário (R$)</label>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      required
                      value={q.valor_unitario || ""}
                      onChange={(e) => updateRow(idx, "valor_unitario", Number(e.target.value))}
                      placeholder="Ex.: 26.50"
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-mono focus:outline-none focus:border-[#0F233C]"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="sm:col-span-2">
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">Fornecedor / Órgão Emissor</label>
                    <input
                      type="text"
                      required
                      value={q.fornecedor_nome}
                      onChange={(e) => updateRow(idx, "fornecedor_nome", e.target.value)}
                      placeholder="Ex.: Papelaria Central Ltda ou Prefeitura de..."
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs focus:outline-none focus:border-[#0F233C]"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">CNPJ (opcional)</label>
                    <input
                      type="text"
                      value={q.fornecedor_cnpj || ""}
                      onChange={(e) => updateRow(idx, "fornecedor_cnpj", e.target.value)}
                      placeholder="00.000.000/0001-00"
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-mono focus:outline-none focus:border-[#0F233C]"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <div className="sm:col-span-2">
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">Link de Auditoria / Nº Orçamento</label>
                    <input
                      type="text"
                      value={q.link_auditoria || ""}
                      onChange={(e) => updateRow(idx, "link_auditoria", e.target.value)}
                      placeholder="URL PNCP, site oficial ou 'Orçamento nº 123/2026'"
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs focus:outline-none focus:border-[#0F233C]"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-600 mb-1">Data da Cotação</label>
                    <input
                      type="date"
                      value={q.data_referencia}
                      onChange={(e) => updateRow(idx, "data_referencia", e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-mono focus:outline-none focus:border-[#0F233C]"
                    />
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <button
              type="button"
              onClick={addRow}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#0F233C] hover:underline cursor-pointer"
            >
              <Plus className="w-3.5 h-3.5" />
              Adicionar Outra Cotação
            </button>

            <label className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 cursor-pointer">
              <FileUp className="w-3.5 h-3.5 text-slate-500" />
              {pdfFile ? `PDF: ${pdfFile.name}` : "Anexar Comprovante PDF (opcional)"}
              <input
                type="file"
                accept=".pdf,application/pdf"
                onChange={(e) => setPdfFile(e.target.files?.[0] || null)}
                className="hidden"
              />
            </label>
          </div>

          <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-200">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg px-4 py-2 text-xs font-semibold text-slate-600 hover:bg-slate-100 cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-lg bg-[#0F233C] px-5 py-2 text-xs font-semibold text-white hover:bg-[#19365B] transition disabled:opacity-60 cursor-pointer"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${submitting ? "animate-spin" : ""}`} />
              {submitting ? "Recalculando Peças 02 a 08..." : "Salvar Cotações e Recalcular Processo"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
