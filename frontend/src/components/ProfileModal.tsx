"use client";

import React, { useRef, useState } from "react";
import { Building2, CheckCircle2, ImagePlus, ShieldCheck, X } from "lucide-react";
import type { InstitutionalProfile } from "@/lib/types";
import { getBrasaoUrl, saveProfile, uploadBrasao } from "@/lib/api";

interface ProfileModalProps {
  open: boolean;
  profile: InstitutionalProfile;
  onClose: () => void;
  onSaved: (updated: InstitutionalProfile) => void;
}

export function ProfileModal({ open, profile, onClose, onSaved }: ProfileModalProps) {
  const [form, setForm] = useState<InstitutionalProfile>(profile);
  const [saving, setSaving] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedOk, setSavedOk] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  React.useEffect(() => {
    if (open) {
      setForm(profile);
      setError(null);
      setSavedOk(false);
    }
  }, [open, profile]);

  if (!open) return null;

  const updateField = (key: keyof InstitutionalProfile, value: string) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const handleBrasaoChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const res = await uploadBrasao(file);
      const next = { ...form, brasao_filename: res.brasao_filename };
      setForm(next);
      onSaved(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao enviar brasão.");
    } finally {
      setUploading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const updated = await saveProfile(form);
      setSavedOk(true);
      onSaved(updated);
      setTimeout(() => onClose(), 550);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Erro ao salvar cadastro institucional.");
    } finally {
      setSaving(false);
    }
  };

  const brasaoUrl = getBrasaoUrl(form.brasao_filename);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/45 backdrop-blur-[2px] p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="profile-modal-title"
    >
      <div className="w-full max-w-3xl rounded-xl bg-white shadow-2xl border border-slate-200 overflow-hidden max-h-[92vh] flex flex-col">
        <div className="flex items-center justify-between px-6 py-4 bg-[#0F233C] text-white">
          <div className="flex items-center gap-3">
            <Building2 className="w-5 h-5 text-emerald-300" />
            <div>
              <h2 id="profile-modal-title" className="text-base font-semibold tracking-tight">
                Cadastro Institucional da Prefeitura (Perfil Padrão)
              </h2>
              <p className="text-xs text-slate-300">
                Estes dados compõem automaticamente o cabeçalho A4 e blocos de assinatura de todas as 8 peças .docx
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-300 hover:text-white hover:bg-white/10 transition"
            aria-label="Fechar cadastro institucional"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="overflow-y-auto p-6 space-y-6">
          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
              {error}
            </div>
          )}
          {savedOk && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4" />
              Perfil institucional salvo como padrão!
            </div>
          )}

          {/* Brasão Upload */}
          <div className="flex flex-col sm:flex-row items-start sm:items-center gap-4 p-4 rounded-lg bg-slate-50 border border-slate-200">
            <div className="w-20 h-20 rounded-lg bg-white border border-slate-200 flex items-center justify-center overflow-hidden shrink-0">
              {brasaoUrl ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={brasaoUrl} alt="Brasão Oficial" className="w-16 h-16 object-contain" />
              ) : (
                <ShieldCheck className="w-8 h-8 text-slate-300" />
              )}
            </div>
            <div className="flex-1">
              <p className="text-sm font-semibold text-slate-900">Brasão Oficial do Município (PNG / JPG)</p>
              <p className="text-xs text-slate-600 mt-0.5">
                Inserido à esquerda do cabeçalho institucional em todas as páginas dos arquivos Word (.docx).
              </p>
              <div className="mt-2.5 flex items-center gap-3">
                <input
                  ref={fileRef}
                  type="file"
                  accept=".png,.jpg,.jpeg,image/png,image/jpeg"
                  onChange={handleBrasaoChange}
                  className="hidden"
                />
                <button
                  type="button"
                  disabled={uploading}
                  onClick={() => fileRef.current?.click()}
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100 transition cursor-pointer"
                >
                  <ImagePlus className="w-3.5 h-3.5" />
                  {uploading ? "Enviando..." : form.brasao_filename ? "Substituir Brasão" : "Enviar Brasão"}
                </button>
                {form.brasao_filename && (
                  <span className="text-xs font-mono text-emerald-700">✓ {form.brasao_filename}</span>
                )}
              </div>
            </div>
          </div>

          {/* Dados da Prefeitura */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="md:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Nome Oficial da Prefeitura</label>
              <input
                type="text"
                required
                value={form.prefeitura_nome}
                onChange={(e) => updateField("prefeitura_nome", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#0F233C]/20 focus:border-[#0F233C]"
                placeholder="Ex.: Prefeitura Municipal de Campinas"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">CNPJ</label>
              <input
                type="text"
                required
                value={form.cnpj}
                onChange={(e) => updateField("cnpj", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm font-mono focus:outline-none focus:ring-2 focus:ring-[#0F233C]/20 focus:border-[#0F233C]"
                placeholder="00.000.000/0001-00"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Município / UF (Foro e Data)</label>
              <input
                type="text"
                required
                value={form.municipio_uf}
                onChange={(e) => updateField("municipio_uf", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#0F233C]/20 focus:border-[#0F233C]"
                placeholder="Ex.: Belo Horizonte/MG"
              />
            </div>

            <div className="md:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Endereço Institucional Completo</label>
              <input
                type="text"
                required
                value={form.endereco}
                onChange={(e) => updateField("endereco", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#0F233C]/20 focus:border-[#0F233C]"
              />
            </div>

            <div className="md:col-span-2">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Secretaria Demandante</label>
              <input
                type="text"
                required
                value={form.secretaria_demandante}
                onChange={(e) => updateField("secretaria_demandante", e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#0F233C]/20 focus:border-[#0F233C]"
              />
            </div>
          </div>

          {/* Autoridades e Responsáveis */}
          <div className="border-t border-slate-200 pt-5">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500 mb-3">
              Responsáveis e Blocos de Assinatura
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Nome do Secretário Demandante</label>
                <input
                  type="text"
                  required
                  value={form.secretario_nome}
                  onChange={(e) => updateField("secretario_nome", e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#0F233C]/20 focus:border-[#0F233C]"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Cargo do Secretário</label>
                <input
                  type="text"
                  required
                  value={form.secretario_cargo}
                  onChange={(e) => updateField("secretario_cargo", e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#0F233C]/20 focus:border-[#0F233C]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Agente de Contratação / Pregoeiro</label>
                <input
                  type="text"
                  required
                  value={form.agente_contratacao_nome}
                  onChange={(e) => updateField("agente_contratacao_nome", e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#0F233C]/20 focus:border-[#0F233C]"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Cargo / Portaria do Agente</label>
                <input
                  type="text"
                  required
                  value={form.agente_contratacao_cargo}
                  onChange={(e) => updateField("agente_contratacao_cargo", e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#0F233C]/20 focus:border-[#0F233C]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Nome do Prefeito Municipal</label>
                <input
                  type="text"
                  required
                  value={form.prefeito_nome}
                  onChange={(e) => updateField("prefeito_nome", e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#0F233C]/20 focus:border-[#0F233C]"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Cargo do Chefe do Executivo</label>
                <input
                  type="text"
                  required
                  value={form.prefeito_cargo}
                  onChange={(e) => updateField("prefeito_cargo", e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-[#0F233C]/20 focus:border-[#0F233C]"
                />
              </div>
            </div>
          </div>

          <div className="flex items-center justify-end gap-3 pt-4 border-t border-slate-200">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg px-4 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 transition cursor-pointer"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={saving}
              className="rounded-lg bg-[#0F233C] px-5 py-2 text-sm font-semibold text-white hover:bg-[#19365B] transition disabled:opacity-60 cursor-pointer"
            >
              {saving ? "Salvando..." : "Salvar como Perfil Padrão"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
