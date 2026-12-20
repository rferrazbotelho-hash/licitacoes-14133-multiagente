"use client";

import React, { useRef, useState } from "react";
import {
  FileSpreadsheet,
  FileText,
  Play,
  Plus,
  Sparkles,
  Table2,
  Trash2,
  Upload,
} from "lucide-react";
import type { ItemInput, QuickParams } from "@/lib/types";
import { parseItemsText, uploadItemsFile } from "@/lib/api";

interface ItemInputPanelProps {
  items: ItemInput[];
  params: QuickParams;
  isRunning: boolean;
  onItemsChange: (items: ItemInput[]) => void;
  onParamsChange: (params: QuickParams) => void;
  onGenerate: () => void;
}

const SAMPLE_ITEMS: ItemInput[] = [
  {
    item: 1,
    descricao: "Papel sulfite A4 75g/m², branco, alcalino, dimensões 210x297mm, resma com 500 folhas",
    unidade: "RESMA",
    quantidade: 250,
    codigo_catalogo: "461828",
  },
  {
    item: 2,
    descricao: "Caneta esferográfica tinta azul, corpo cristal transparente, ponta média 1.0mm",
    unidade: "UN",
    quantidade: 600,
    codigo_catalogo: "432735",
  },
  {
    item: 3,
    descricao: "Café torrado e moído, qualidade superior, embalagem a vácuo de 500g, selo ABIC",
    unidade: "PCT",
    quantidade: 120,
    codigo_catalogo: "463591",
  },
];

export function ItemInputPanel({
  items,
  params,
  isRunning,
  onItemsChange,
  onParamsChange,
  onGenerate,
}: ItemInputPanelProps) {
  const [mode, setMode] = useState<"table" | "text" | "upload">("table");
  const [rawText, setRawText] = useState(
    "1 | Papel sulfite A4 75g/m² resma 500 folhas | RESMA | 250 | 461828\n" +
      "2 | Caneta esferográfica azul ponta média 1.0mm | UN | 600 | 432735\n" +
      "3 | Café torrado e moído embalagem a vácuo 500g | PCT | 120 | 463591"
  );
  const [parseMsg, setParseMsg] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [busyParse, setBusyParse] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleAddRow = () => {
    const nextNum = items.length > 0 ? Math.max(...items.map((i) => i.item)) + 1 : 1;
    onItemsChange([
      ...items,
      { item: nextNum, descricao: "", unidade: "UN", quantidade: 1, codigo_catalogo: "" },
    ]);
  };

  const handleRemoveRow = (idx: number) => {
    const next = items.filter((_, i) => i !== idx).map((it, i) => ({ ...it, item: i + 1 }));
    onItemsChange(next);
  };

  const handleEditRow = (idx: number, field: keyof ItemInput, value: string | number) => {
    const next = items.map((it, i) => (i === idx ? { ...it, [field]: value } : it));
    onItemsChange(next);
  };

  const handleParseFreeText = async () => {
    setBusyParse(true);
    setParseMsg(null);
    try {
      const parsed = await parseItemsText(rawText);
      onItemsChange(parsed);
      setParseMsg({ type: "ok", text: `${parsed.length} item(ns) importado(s) com sucesso!` });
      setMode("table");
    } catch (err) {
      setParseMsg({
        type: "err",
        text: err instanceof Error ? err.message : "Erro ao interpretar lista.",
      });
    } finally {
      setBusyParse(false);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusyParse(true);
    setParseMsg(null);
    try {
      const parsed = await uploadItemsFile(file);
      onItemsChange(parsed);
      setParseMsg({
        type: "ok",
        text: `Planilha "${file.name}" importada: ${parsed.length} item(ns) carregado(s).`,
      });
      setMode("table");
    } catch (err) {
      setParseMsg({
        type: "err",
        text: err instanceof Error ? err.message : "Erro ao processar planilha.",
      });
    } finally {
      setBusyParse(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const validItemsCount = items.filter((i) => i.descricao.trim().length >= 2 && i.quantidade > 0).length;

  return (
    <section className="rounded-xl bg-white border border-slate-200 shadow-xs overflow-hidden">
      {/* Header */}
      <div className="px-5 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-2 bg-slate-50/70">
        <div>
          <h2 className="text-sm font-bold text-slate-900">1. Entrada Única do Processo</h2>
          <p className="text-xs text-slate-500">
            Informe a Lista de Itens e parâmetros rápidos para disparar os 8 bots especialistas
          </p>
        </div>
        <button
          type="button"
          onClick={() => {
            onItemsChange(SAMPLE_ITEMS);
            setMode("table");
            setParseMsg({ type: "ok", text: "Exemplo municipal carregado (3 itens com CATMAT)." });
          }}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 transition cursor-pointer"
        >
          <Sparkles className="w-3.5 h-3.5 text-emerald-700" />
          Carregar Exemplo
        </button>
      </div>

      <div className="p-5 space-y-5">
        {/* Parâmetros Rápidos */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label htmlFor="param-processo" className="block text-[11px] font-semibold uppercase tracking-wide text-slate-600 mb-1">
              Nº Processo
            </label>
            <input
              id="param-processo"
              type="text"
              value={params.numero_processo}
              onChange={(e) => onParamsChange({ ...params, numero_processo: e.target.value })}
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm font-mono focus:outline-none focus:border-[#0F233C]"
            />
          </div>

          <div>
            <label htmlFor="param-modalidade" className="block text-[11px] font-semibold uppercase tracking-wide text-slate-600 mb-1">
              Modalidade
            </label>
            <select
              id="param-modalidade"
              value={params.modalidade}
              onChange={(e) => onParamsChange({ ...params, modalidade: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm focus:outline-none focus:border-[#0F233C]"
            >
              <option value="Pregão Eletrônico">Pregão Eletrônico</option>
              <option value="Dispensa de Licitação">Dispensa de Licitação (Art. 75)</option>
              <option value="Concorrência Eletrônica">Concorrência Eletrônica</option>
              <option value="Inexigibilidade">Inexigibilidade (Art. 74)</option>
            </select>
          </div>

          <div>
            <label htmlFor="param-criterio" className="block text-[11px] font-semibold uppercase tracking-wide text-slate-600 mb-1">
              Critério de Julgamento
            </label>
            <select
              id="param-criterio"
              value={params.criterio_julgamento}
              onChange={(e) => onParamsChange({ ...params, criterio_julgamento: e.target.value })}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm focus:outline-none focus:border-[#0F233C]"
            >
              <option value="Menor Preço por Item">Menor Preço por Item</option>
              <option value="Menor Preço por Lote">Menor Preço por Lote</option>
              <option value="Menor Preço Global">Menor Preço Global</option>
              <option value="Maior Desconto">Maior Desconto</option>
            </select>
          </div>

          <div>
            <label htmlFor="param-exercicio" className="block text-[11px] font-semibold uppercase tracking-wide text-slate-600 mb-1">
              Exercício
            </label>
            <input
              id="param-exercicio"
              type="number"
              min={2024}
              max={2035}
              value={params.exercicio_financeiro}
              onChange={(e) =>
                onParamsChange({ ...params, exercicio_financeiro: Number(e.target.value) || 2026 })
              }
              className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm font-mono focus:outline-none focus:border-[#0F233C]"
            />
          </div>
        </div>

        {/* Objeto opcional + SRP */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="sm:col-span-2">
            <label htmlFor="param-objeto" className="block text-[11px] font-semibold uppercase tracking-wide text-slate-600 mb-1">
              Objeto Resumido (opcional — inferido automaticamente dos itens)
            </label>
            <input
              id="param-objeto"
              type="text"
              value={params.objeto_resumido || ""}
              onChange={(e) => onParamsChange({ ...params, objeto_resumido: e.target.value })}
              placeholder="Ex.: Aquisição de materiais de expediente e copa para as secretarias municipais"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:outline-none focus:border-[#0F233C]"
            />
          </div>
          <div className="flex items-end">
            <label className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700 w-full cursor-pointer">
              <input
                type="checkbox"
                checked={params.usar_sistema_registro_precos}
                onChange={(e) =>
                  onParamsChange({ ...params, usar_sistema_registro_precos: e.target.checked })
                }
                className="rounded border-slate-300 accent-[#0F233C]"
              />
              Sistema de Registro de Preços (SRP)
            </label>
          </div>
        </div>

        {/* Tabs Lista de Itens */}
        <div className="border-t border-slate-200 pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div className="inline-flex rounded-lg bg-slate-100 p-0.5 border border-slate-200">
              <button
                type="button"
                onClick={() => setMode("table")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                  mode === "table" ? "bg-white text-[#0F233C] shadow-xs" : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <Table2 className="w-3.5 h-3.5" />
                Tabela ({items.length})
              </button>
              <button
                type="button"
                onClick={() => setMode("text")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                  mode === "text" ? "bg-white text-[#0F233C] shadow-xs" : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <FileText className="w-3.5 h-3.5" />
                Texto Livre
              </button>
              <button
                type="button"
                onClick={() => setMode("upload")}
                className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                  mode === "upload" ? "bg-white text-[#0F233C] shadow-xs" : "text-slate-600 hover:text-slate-900"
                }`}
              >
                <FileSpreadsheet className="w-3.5 h-3.5" />
                Planilha (.xlsx/.csv)
              </button>
            </div>

            {mode === "table" && (
              <button
                type="button"
                onClick={handleAddRow}
                className="inline-flex items-center gap-1 text-xs font-semibold text-[#0F233C] hover:underline cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" />
                Adicionar Item
              </button>
            )}
          </div>

          {parseMsg && (
            <div
              className={`mb-3 rounded-lg px-3 py-2 text-xs font-medium border ${
                parseMsg.type === "ok"
                  ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                  : "bg-red-50 border-red-200 text-red-800"
              }`}
            >
              {parseMsg.text}
            </div>
          )}

          {mode === "table" && (
            <div className="overflow-x-auto rounded-lg border border-slate-200">
              <table className="w-full text-left text-xs min-w-[460px]">
                <thead className="bg-slate-100 text-slate-700 font-semibold border-b border-slate-200">
                  <tr>
                    <th className="px-2 py-2 w-10 text-center">#</th>
                    <th className="px-2 py-2 min-w-[200px]">Descrição do Item</th>
                    <th className="px-1.5 py-2 w-18">Unid.</th>
                    <th className="px-1.5 py-2 w-16 text-right">Qtd.</th>
                    <th className="px-1.5 py-2 w-20">CATMAT</th>
                    <th className="px-1 py-2 w-8" />
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {items.map((it, idx) => (
                    <tr key={idx} className="hover:bg-slate-50/70">
                      <td className="px-1.5 py-1.5 text-center font-mono text-slate-500">{it.item}</td>
                      <td className="px-1.5 py-1.5">
                        <input
                          type="text"
                          value={it.descricao}
                          onChange={(e) => handleEditRow(idx, "descricao", e.target.value)}
                          placeholder="Descrição técnica do bem ou serviço..."
                          title={it.descricao}
                          className="w-full rounded border border-transparent hover:border-slate-300 focus:border-[#0F233C] focus:bg-white px-2 py-1 text-xs focus:outline-none"
                        />
                      </td>
                      <td className="px-1 py-1.5">
                        <input
                          type="text"
                          value={it.unidade}
                          onChange={(e) => handleEditRow(idx, "unidade", e.target.value)}
                          className="w-full rounded border border-transparent hover:border-slate-300 focus:border-[#0F233C] focus:bg-white px-1.5 py-1 text-[11px] font-mono uppercase focus:outline-none"
                        />
                      </td>
                      <td className="px-1 py-1.5">
                        <input
                          type="number"
                          min={0.01}
                          step="any"
                          value={it.quantidade}
                          onChange={(e) => handleEditRow(idx, "quantidade", Number(e.target.value) || 0)}
                          className="w-full rounded border border-transparent hover:border-slate-300 focus:border-[#0F233C] focus:bg-white px-1.5 py-1 text-[11px] font-mono text-right focus:outline-none"
                        />
                      </td>
                      <td className="px-1 py-1.5">
                        <input
                          type="text"
                          value={it.codigo_catalogo || ""}
                          onChange={(e) => handleEditRow(idx, "codigo_catalogo", e.target.value)}
                          placeholder="Opcional"
                          className="w-full rounded border border-transparent hover:border-slate-300 focus:border-[#0F233C] focus:bg-white px-1.5 py-1 text-[11px] font-mono focus:outline-none"
                        />
                      </td>
                      <td className="px-1 py-1.5 text-center">
                        <button
                          type="button"
                          onClick={() => handleRemoveRow(idx)}
                          className="p-1 text-slate-400 hover:text-red-600 rounded transition cursor-pointer"
                          title="Remover item"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))}
                  {items.length === 0 && (
                    <tr>
                      <td colSpan={6} className="px-4 py-6 text-center text-slate-400">
                        Nenhum item na lista. Clique em &quot;Adicionar Item&quot; ou &quot;Carregar Exemplo&quot;.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}

          {mode === "text" && (
            <div className="space-y-2.5">
              <p className="text-xs text-slate-500">
                Cole sua lista no formato <code className="font-mono bg-slate-100 px-1.5 py-0.5 rounded">Item | Descrição | Unidade | Quantidade</code> (um item por linha; aceita também <code className="font-mono">;</code> ou Tab do Excel).
              </p>
              <textarea
                rows={5}
                value={rawText}
                onChange={(e) => setRawText(e.target.value)}
                className="w-full rounded-lg border border-slate-300 p-3 text-xs font-mono focus:outline-none focus:border-[#0F233C]"
              />
              <button
                type="button"
                disabled={busyParse}
                onClick={handleParseFreeText}
                className="rounded-lg bg-slate-800 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-900 transition cursor-pointer"
              >
                {busyParse ? "Interpretando..." : "Interpretar e Carregar na Tabela"}
              </button>
            </div>
          )}

          {mode === "upload" && (
            <div className="rounded-lg border-2 border-dashed border-slate-300 bg-slate-50 p-6 text-center">
              <Upload className="w-7 h-7 text-slate-400 mx-auto mb-2" />
              <p className="text-xs font-semibold text-slate-700">
                Envie uma planilha Excel (.xlsx) ou CSV (.csv)
              </p>
              <p className="text-[11px] text-slate-500 mt-1">
                Colunas esperadas: Item | Descrição | Unidade | Quantidade (e CATMAT opcional)
              </p>
              <input
                ref={fileInputRef}
                type="file"
                accept=".xlsx,.csv"
                onChange={handleFileUpload}
                className="hidden"
              />
              <button
                type="button"
                disabled={busyParse}
                onClick={() => fileInputRef.current?.click()}
                className="mt-3 rounded-lg bg-white border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-100 transition cursor-pointer"
              >
                {busyParse ? "Lendo planilha..." : "Selecionar Arquivo .xlsx / .csv"}
              </button>
            </div>
          )}
        </div>

        {/* Primary CTA */}
        <div className="pt-2 flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3">
          <p className="text-xs text-slate-500">
            <span className="font-semibold text-slate-800">{validItemsCount}</span> item(ns) pronto(s) para a esteira sequencial de 8 bots + API PNCP.
          </p>
          <button
            id="btn-gerar-processo-completo"
            type="button"
            disabled={isRunning || validItemsCount === 0}
            onClick={onGenerate}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-[#0F233C] px-6 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-[#19365B] transition disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
          >
            <Play className="w-4 h-4 fill-current" />
            {isRunning ? "Executando Esteira Multiagente..." : "Gerar Processo Completo"}
          </button>
        </div>
      </div>
    </section>
  );
}
