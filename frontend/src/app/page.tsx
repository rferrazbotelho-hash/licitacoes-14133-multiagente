"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  Building2,
  CheckCircle2,
  Clock,
  Landmark,
  Settings2,
  ShieldCheck,
  Wifi,
  WifiOff,
} from "lucide-react";
import type {
  InstitutionalProfile,
  ItemInput,
  ProcessListItem,
  ProcessState,
  QuickParams,
} from "@/lib/types";
import {
  checkHealth,
  createProcess,
  fetchProfile,
  formatBRL,
  getBrasaoUrl,
  getProcess,
  listProcesses,
  subscribeProcessStream,
} from "@/lib/api";
import { ProfileModal } from "@/components/ProfileModal";
import { ItemInputPanel } from "@/components/ItemInputPanel";
import { PipelineStepper } from "@/components/PipelineStepper";
import { DocumentPreview } from "@/components/DocumentPreview";
import { ManualQuoteModal } from "@/components/ManualQuoteModal";

const DEFAULT_PROFILE: InstitutionalProfile = {
  prefeitura_nome: "Prefeitura Municipal de Modelo",
  cnpj: "00.000.000/0001-00",
  endereco: "Praça da Matriz, nº 100, Centro — CEP 00000-000",
  municipio_uf: "Modelo/MG",
  secretaria_demandante: "Secretaria Municipal de Administração e Planejamento",
  secretario_nome: "João Carlos da Silva",
  secretario_cargo: "Secretário Municipal de Administração",
  agente_contratacao_nome: "Maria Fernanda Oliveira",
  agente_contratacao_cargo: "Agente de Contratação — Portaria nº 012/2026",
  prefeito_nome: "Roberto Almeida Santos",
  prefeito_cargo: "Prefeito Municipal",
  brasao_filename: null,
};

const DEFAULT_ITEMS: ItemInput[] = [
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
];

const DEFAULT_PARAMS: QuickParams = {
  modalidade: "Pregão Eletrônico",
  criterio_julgamento: "Menor Preço por Item",
  exercicio_financeiro: 2026,
  numero_processo: "001/2026",
  objeto_resumido: "",
  prazo_entrega_dias: 15,
  vigencia_meses: 12,
  dotacao_orcamentaria:
    "A ser certificada pelo Setor de Contabilidade — Exercício vigente (Art. 18 e Art. 150 da Lei nº 14.133/2021)",
  usar_sistema_registro_precos: false,
};

export default function HomePage() {
  const [profile, setProfile] = useState<InstitutionalProfile>(DEFAULT_PROFILE);
  const [items, setItems] = useState<ItemInput[]>(DEFAULT_ITEMS);
  const [params, setParams] = useState<QuickParams>(DEFAULT_PARAMS);
  const [history, setHistory] = useState<ProcessListItem[]>([]);
  const [processState, setProcessState] = useState<ProcessState | null>(null);
  const [selectedBotId, setSelectedBotId] = useState<number>(1);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);
  const [profileModalOpen, setProfileModalOpen] = useState(false);
  const [manualModalState, setManualModalState] = useState<{ open: boolean; itemNum?: number }>({
    open: false,
  });
  const [errorBanner, setErrorBanner] = useState<string | null>(null);

  const unsubscribeRef = useRef<(() => void) | null>(null);

  const refreshHistory = useCallback(async () => {
    try {
      const list = await listProcesses();
      setHistory(list);
    } catch {
      // ignore if offline
    }
  }, []);

  useEffect(() => {
    (async () => {
      try {
        await checkHealth();
        setBackendOnline(true);
        const [prof, procs] = await Promise.all([fetchProfile(), listProcesses()]);
        setProfile(prof);
        setHistory(procs);
      } catch {
        setBackendOnline(false);
      }
    })();

    return () => {
      unsubscribeRef.current?.();
    };
  }, []);

  const attachStream = useCallback(
    (processId: string) => {
      unsubscribeRef.current?.();
      unsubscribeRef.current = subscribeProcessStream(processId, {
        onState: (nextState) => {
          setProcessState(nextState);
          if (nextState.current_bot > 0 && nextState.status === "running") {
            setSelectedBotId(nextState.current_bot);
          }
        },
        onLog: (entry) => {
          setProcessState((prev) => {
            if (!prev) return prev;
            const last = prev.logs[prev.logs.length - 1];
            if (last && last.timestamp === entry.timestamp && last.message === entry.message) {
              return prev;
            }
            return { ...prev, logs: [...prev.logs, entry] };
          });
        },
        onDone: () => {
          refreshHistory();
        },
        onError: async () => {
          try {
            const latest = await getProcess(processId);
            setProcessState(latest);
          } catch {
            // ignore
          }
        },
      });
    },
    [refreshHistory]
  );

  const handleGenerate = async () => {
    setErrorBanner(null);
    const cleanedItems = items
      .filter((i) => i.descricao.trim().length >= 2 && i.quantidade > 0)
      .map((i, idx) => ({ ...i, item: idx + 1 }));
    if (cleanedItems.length === 0) {
      setErrorBanner("Adicione pelo menos 1 item válido antes de iniciar os bots.");
      return;
    }

    try {
      const created = await createProcess({
        profile,
        items: cleanedItems,
        params,
      });
      setProcessState(created);
      setSelectedBotId(1);
      if (created.status === "running" || created.status === "queued") {
        attachStream(created.process_id);
      }
      refreshHistory();
    } catch (err) {
      setErrorBanner(
        err instanceof Error
          ? err.message
          : "Não foi possível conectar ao backend FastAPI (verifique se está rodando na porta 8000)."
      );
    }
  };

  const handleLoadHistoryProcess = async (processId: string) => {
    if (!processId) return;
    setErrorBanner(null);
    try {
      const loaded = await getProcess(processId);
      setProcessState(loaded);
      setSelectedBotId(1);
      if (loaded.status === "running") {
        attachStream(loaded.process_id);
      }
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : "Erro ao carregar processo.");
    }
  };

  const isRunning = processState?.status === "running";
  const brasaoUrl = getBrasaoUrl(profile.brasao_filename);

  return (
    <div className="min-h-screen flex flex-col">
      {/* Institutional Navigation Bar */}
      <header className="sticky top-0 z-30 bg-[#0F233C] text-white border-b border-slate-800 shadow-xs">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-lg bg-white/10 border border-white/15 flex items-center justify-center shrink-0 overflow-hidden">
              {brasaoUrl ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={brasaoUrl} alt="Brasão" className="w-7 h-7 object-contain" />
              ) : (
                <Landmark className="w-5 h-5 text-emerald-300" />
              )}
            </div>
            <div className="min-w-0">
              <h1 className="text-sm sm:text-base font-bold tracking-tight truncate">
                LicitaFlow 14.133 — Esteira Multiagente de Licitações
              </h1>
              <p className="text-[11px] text-slate-300 truncate">
                {profile.prefeitura_nome} • {profile.secretaria_demandante}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            {/* History dropdown */}
            {history.length > 0 && (
              <div className="hidden md:flex items-center gap-1.5 bg-white/10 rounded-lg px-2.5 py-1.5 border border-white/15">
                <Clock className="w-3.5 h-3.5 text-slate-300" />
                <select
                  aria-label="Processos anteriores"
                  value={processState?.process_id || ""}
                  onChange={(e) => handleLoadHistoryProcess(e.target.value)}
                  className="bg-transparent text-xs text-white focus:outline-none max-w-[200px] cursor-pointer"
                >
                  <option value="" className="text-slate-900">
                    Processos salvos ({history.length})
                  </option>
                  {history.map((h) => (
                    <option key={h.process_id} value={h.process_id} className="text-slate-900">
                      Proc. {h.numero_processo} — {formatBRL(h.valor_global_estimado)}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {/* Institutional Profile button */}
            <button
              id="btn-cadastro-institucional"
              type="button"
              onClick={() => setProfileModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-white/10 hover:bg-white/20 border border-white/15 px-3 py-1.5 text-xs font-semibold text-white transition cursor-pointer"
            >
              <Settings2 className="w-3.5 h-3.5 text-emerald-300" />
              <span className="hidden sm:inline">Cadastro da Prefeitura</span>
            </button>

            {/* Backend Connection Indicator */}
            <div
              title={backendOnline ? "API FastAPI conectada" : "Backend FastAPI desconectado"}
              className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[11px] font-mono border ${
                backendOnline
                  ? "bg-emerald-500/15 border-emerald-400/30 text-emerald-200"
                  : "bg-red-500/15 border-red-400/30 text-red-200"
              }`}
            >
              {backendOnline ? <Wifi className="w-3.5 h-3.5" /> : <WifiOff className="w-3.5 h-3.5" />}
              <span className="hidden lg:inline">{backendOnline ? "API PNCP Ativa" : "Offline"}</span>
            </div>
          </div>
        </div>
      </header>

      {/* Institutional Summary Strip */}
      <div className="bg-white border-b border-slate-200">
        <div className="max-w-[1440px] mx-auto px-4 sm:px-6 py-2.5 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-600">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="inline-flex items-center gap-1.5 font-medium text-slate-800">
              <Building2 className="w-3.5 h-3.5 text-[#0F233C]" />
              CNPJ: <span className="font-mono">{profile.cnpj}</span>
            </span>
            <span>
              <strong>Secretário:</strong> {profile.secretario_nome}
            </span>
            <span>
              <strong>Agente de Contratação:</strong> {profile.agente_contratacao_nome}
            </span>
            <span>
              <strong>Prefeito:</strong> {profile.prefeito_nome}
            </span>
          </div>
          <div className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-emerald-800">
            <ShieldCheck className="w-3.5 h-3.5" />
            Lei nº 14.133/2021 • IN SEGES/ME nº 65/2021 • Anti-Alucinação PNCP
          </div>
        </div>
      </div>

      {/* Main Content */}
      <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 sm:px-6 py-6 space-y-5">
        {errorBanner && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-xs font-medium text-red-800 flex items-center justify-between">
            <span>{errorBanner}</span>
            <button
              type="button"
              onClick={() => setErrorBanner(null)}
              className="font-bold underline ml-4 cursor-pointer"
            >
              Fechar
            </button>
          </div>
        )}

        {processState && processState.status === "completed" && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-900 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-700" />
              <span>
                <strong>Processo Administrativo nº {processState.params.numero_processo} concluído!</strong>{" "}
                Todas as 8 peças Word (.docx) em padrão A4 ABNT foram geradas com valor global estimado de{" "}
                <strong className="font-mono">{formatBRL(processState.pricing?.valor_global_estimado)}</strong>.
              </span>
            </div>
          </div>
        )}

        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          {/* Left Column: Single Input + 8-Bot Pipeline Stepper */}
          <div className="xl:col-span-5 space-y-6">
            <ItemInputPanel
              items={items}
              params={params}
              isRunning={isRunning}
              onItemsChange={setItems}
              onParamsChange={setParams}
              onGenerate={handleGenerate}
            />

            <PipelineStepper
              processState={processState}
              selectedBotId={selectedBotId}
              onSelectBot={setSelectedBotId}
            />
          </div>

          {/* Right Column: Official A4 Preview & PNCP Audit Trail */}
          <div className="xl:col-span-7 xl:sticky xl:top-20">
            <DocumentPreview
              processState={processState}
              selectedBotId={selectedBotId}
              onOpenManualQuote={(itemNum) => setManualModalState({ open: true, itemNum })}
            />
          </div>
        </div>
      </main>

      {/* Institutional Profile Modal */}
      <ProfileModal
        open={profileModalOpen}
        profile={profile}
        onClose={() => setProfileModalOpen(false)}
        onSaved={(updated) => setProfile(updated)}
      />

      {/* Anti-Hallucination Manual Quotation Fallback Modal */}
      {processState && (
        <ManualQuoteModal
          open={manualModalState.open}
          processState={processState}
          defaultItemNumber={manualModalState.itemNum}
          onClose={() => setManualModalState({ open: false })}
          onUpdated={(updated) => {
            setProcessState(updated);
            refreshHistory();
          }}
        />
      )}
    </div>
  );
}
