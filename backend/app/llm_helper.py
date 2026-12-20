from __future__ import annotations

from typing import Optional

import httpx

from app.config import settings


async def enrich_legal_prose(
    section_name: str,
    deterministic_draft: str,
    context_summary: str,
) -> str:
    """
    Opcionalmente aprimora a redação jurídica/administrativa usando OpenAI ou Gemini
    quando configurado via .env (LLM_PROVIDER=openai|gemini).
    IMPORTANTE: Nunca utilizado para gerar preços, quantidades ou fornecedores.
    Se LLM_PROVIDER=none ou em caso de falha/timeout, retorna o texto determinístico validado.
    """
    provider = (settings.llm_provider or "none").strip().lower()
    if provider == "none":
        return deterministic_draft

    system_prompt = (
        "Você é um Procurador Municipal e Especialista Sênior em Licitações Públicas "
        "(Lei nº 14.133/2021). Aprimore a clareza técnico-jurídica do texto administrativo abaixo "
        "em português formal brasileiro. REGRA ABSOLUTA: NÃO altere nem invente valores monetários, "
        "quantidades, CNPJs, nomes de fornecedores ou números de processos. Retorne apenas o texto "
        "aprimorado em parágrafos limpos, sem markdown."
    )
    user_prompt = (
        f"Seção: {section_name}\n"
        f"Contexto do processo: {context_summary}\n\n"
        f"Texto-base validado:\n{deterministic_draft}"
    )

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            if provider == "openai" and settings.openai_api_key:
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.openai_api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": settings.openai_model,
                        "temperature": 0.2,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                if resp.status_code == 200:
                    content = resp.json()["choices"][0]["message"]["content"].strip()
                    if content:
                        return content

            elif provider == "gemini" and settings.gemini_api_key:
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{settings.gemini_model}:generateContent?key={settings.gemini_api_key}"
                )
                resp = await client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                        "generationConfig": {"temperature": 0.2},
                    },
                )
                if resp.status_code == 200:
                    candidates = resp.json().get("candidates") or []
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts") or []
                        if parts and parts[0].get("text"):
                            return parts[0]["text"].strip()
    except Exception:
        pass

    return deterministic_draft
