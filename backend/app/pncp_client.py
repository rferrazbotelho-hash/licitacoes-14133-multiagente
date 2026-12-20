from __future__ import annotations

import math
import re
import statistics
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

import httpx

from app.config import settings
from app.models import ItemInput, ItemPricingResult, ManualQuoteInput, PriceQuote, PricingSummary

STOPWORDS_PT = {
    "de", "da", "do", "das", "dos", "para", "com", "sem", "em", "na", "no", "nas", "nos",
    "por", "ou", "e", "a", "o", "as", "os", "um", "uma", "uns", "umas", "ao", "aos",
    "tipo", "cor", "tamanho", "modelo", "marca", "unidade", "caixa", "pacote", "resma",
    "litro", "metro", "peca", "un", "cx", "pct", "kg", "ml", "cm", "mm", "serv", "servico",
}


def _normalize_text(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.lower())
    ascii_text = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9\s]", " ", ascii_text)


def _extract_keywords(description: str, max_terms: int = 4) -> list[str]:
    norm = _normalize_text(description)
    tokens = [t for t in norm.split() if len(t) >= 3 and t not in STOPWORDS_PT and not t.isdigit()]
    seen: set[str] = set()
    unique: list[str] = []
    for t in tokens:
        if t not in seen:
            seen.add(t)
            unique.append(t)
        if len(unique) >= max_terms:
            break
    return unique


def _token_similarity(query_desc: str, candidate_desc: str) -> float:
    q_tokens = set(_extract_keywords(query_desc, max_terms=10))
    c_tokens = set(_extract_keywords(candidate_desc, max_terms=15))
    if not q_tokens or not c_tokens:
        return 0.0
    intersection = q_tokens & c_tokens
    return len(intersection) / len(q_tokens)


def _safe_filename(name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "_", name)
    return cleaned[:100].strip("_") or "comprovante_pncp.pdf"


def sanitize_and_calculate_statistics(
    item: ItemInput,
    quotes: list[PriceQuote],
    extra_notes: Optional[list[str]] = None,
) -> ItemPricingResult:
    """
    Aplica saneamento estatístico rigoroso conforme Art. 23 da Lei nº 14.133/2021
    e IN SEGES/ME nº 65/2021 (identificação de outliers via IQR / desvio padrão e
    seleção automática de Média Saneada se CV <= 25% ou Mediana Saneada se CV > 25%).
    """
    notes = list(extra_notes or [])
    # Reset discard flags before recalculating
    clean_quotes = [q.model_copy(update={"descartado_outlier": False, "motivo_descarte": None}) for q in quotes if q.valor_unitario > 0]

    if not clean_quotes:
        notes.append(
            "Nenhuma cotação válida retornada pela API do PNCP para este item. "
            "Regra Anti-Alucinação ativa: nenhum preço foi inventado. "
            "Insira cotações manuais auditáveis (Art. 23, § 1º, IV) no painel para recalcular."
        )
        return ItemPricingResult(
            item=item.item,
            descricao=item.descricao,
            unidade=item.unidade,
            quantidade=item.quantidade,
            codigo_catalogo=item.codigo_catalogo,
            status="PENDENTE_COTACAO_MANUAL",
            cotacoes=[],
            total_amostras_brutas=0,
            total_amostras_validas=0,
            outliers_removidos=0,
            metodo_escolhido="Pendente de Cotação Manual",
            preco_unitario_referencia=0.0,
            preco_total_estimado=0.0,
            observacoes_auditoria=notes,
        )

    raw_values = [q.valor_unitario for q in clean_quotes]
    media_bruta = round(statistics.mean(raw_values), 4)

    # Outlier detection when >= 3 quotes
    if len(clean_quotes) >= 3:
        sorted_vals = sorted(raw_values)
        median_raw = statistics.median(sorted_vals)
        stdev_raw = statistics.stdev(sorted_vals) if len(set(sorted_vals)) > 1 else 0.0
        cv_raw = (stdev_raw / media_bruta * 100.0) if media_bruta > 0 else 0.0

        if len(sorted_vals) >= 4:
            quantiles = statistics.quantiles(sorted_vals, n=4, method="inclusive")
            q1, _, q3 = quantiles[0], quantiles[1], quantiles[2]
            iqr = q3 - q1
            lower_fence = max(0.0, q1 - 1.5 * iqr)
            upper_fence = q3 + 1.5 * iqr
            for q in clean_quotes:
                if iqr > 0 and q.valor_unitario < lower_fence:
                    q.descartado_outlier = True
                    q.motivo_descarte = (
                        f"Outlier inferior (inexequível: R$ {q.valor_unitario:.2f} < limite IQR R$ {lower_fence:.2f})"
                    )
                elif iqr > 0 and q.valor_unitario > upper_fence:
                    q.descartado_outlier = True
                    q.motivo_descarte = (
                        f"Outlier superior (sobrepreço: R$ {q.valor_unitario:.2f} > limite IQR R$ {upper_fence:.2f})"
                    )
        elif cv_raw > 25.0 and median_raw > 0:
            # For n == 3 with high dispersion, discard extreme deviation > 50% below or > 75% above median
            for q in clean_quotes:
                if q.valor_unitario < median_raw * 0.50:
                    q.descartado_outlier = True
                    q.motivo_descarte = "Outlier inferior (> 50% abaixo da mediana — CV bruto > 25%)"
                elif q.valor_unitario > median_raw * 1.75:
                    q.descartado_outlier = True
                    q.motivo_descarte = "Outlier superior (> 75% acima da mediana — CV bruto > 25%)"

        # Also check +/- 2 sigma if still high dispersion and enough samples remain
        valid_after_iqr = [q for q in clean_quotes if not q.descartado_outlier]
        if len(valid_after_iqr) >= 4:
            v_vals = [q.valor_unitario for q in valid_after_iqr]
            v_mean = statistics.mean(v_vals)
            v_std = statistics.stdev(v_vals) if len(set(v_vals)) > 1 else 0.0
            if v_std > 0 and (v_std / v_mean * 100.0) > 25.0:
                for q in valid_after_iqr:
                    z = abs(q.valor_unitario - v_mean) / v_std
                    if z > 2.0:
                        q.descartado_outlier = True
                        q.motivo_descarte = f"Outlier estatístico (|z| = {z:.2f} > 2,0σ — IN SEGES/ME nº 65/2021)"

        # Guarantee at least 1 valid sample remains
        if not any(not q.descartado_outlier for q in clean_quotes):
            closest = min(clean_quotes, key=lambda q: abs(q.valor_unitario - median_raw))
            closest.descartado_outlier = False
            closest.motivo_descarte = None

    valid_quotes = [q for q in clean_quotes if not q.descartado_outlier]
    outliers_removed = len(clean_quotes) - len(valid_quotes)
    valid_values = [q.valor_unitario for q in valid_quotes]

    media_saneada = round(statistics.mean(valid_values), 2)
    mediana_saneada = round(statistics.median(valid_values), 2)
    desvio_padrao = round(statistics.stdev(valid_values), 4) if len(valid_values) >= 2 else 0.0
    cv_pct = round((desvio_padrao / media_saneada * 100.0), 2) if (media_saneada > 0 and len(valid_values) >= 2) else 0.0

    # Method selection according to IN SEGES/ME nº 65/2021
    if len(valid_values) == 1:
        metodo = "Preço Único Validado (recomenda-se complementar até 3 fontes — IN 65/2021)"
        preco_ref = media_saneada
        notes.append("Amostra única válida. Recomenda-se justificativa expressa nos autos (Art. 6º, § 5º, IN 65/2021).")
    elif cv_pct <= 25.0:
        metodo = f"Média Saneada (CV = {cv_pct:.2f}% ≤ 25% — amostra homogênea)"
        preco_ref = media_saneada
    else:
        metodo = f"Mediana Saneada (CV = {cv_pct:.2f}% > 25% — amostra heterogênea)"
        preco_ref = mediana_saneada
        notes.append(
            f"Coeficiente de variação de {cv_pct:.2f}% (acima de 25%): adotada a Mediana Saneada "
            "para mitigar distorções extremas conforme boas práticas da IN SEGES/ME nº 65/2021."
        )

    if len(valid_values) == 2:
        notes.append("Duas amostras válidas obtidas. Recomenda-se registrar justificativa ou complementar com 3ª fonte.")

    if outliers_removed > 0:
        notes.append(f"{outliers_removed} amostra(s) descartada(s) no saneamento estatístico por discrepância.")

    # Determine origin status
    sources = {q.fonte for q in valid_quotes}
    has_manual = "COTACAO_MANUAL" in sources
    has_official = any(s != "COTACAO_MANUAL" for s in sources)
    if has_official and has_manual:
        status = "COTADO_MISTO"
    elif has_official:
        status = "COTADO_PNCP"
    else:
        status = "COTADO_MANUAL"

    preco_total = round(preco_ref * item.quantidade, 2)

    return ItemPricingResult(
        item=item.item,
        descricao=item.descricao,
        unidade=item.unidade,
        quantidade=item.quantidade,
        codigo_catalogo=item.codigo_catalogo,
        status=status,
        cotacoes=clean_quotes,
        total_amostras_brutas=len(clean_quotes),
        total_amostras_validas=len(valid_quotes),
        outliers_removidos=outliers_removed,
        media_bruta=round(media_bruta, 2),
        media_saneada=media_saneada,
        mediana_saneada=mediana_saneada,
        desvio_padrao=round(desvio_padrao, 2),
        coeficiente_variacao_pct=cv_pct,
        metodo_escolhido=metodo,
        preco_unitario_referencia=preco_ref,
        preco_total_estimado=preco_total,
        observacoes_auditoria=notes,
    )


class PNCPClient:
    """
    Cliente HTTP assíncrono oficial para consulta real de preços e download de
    contratos/atas/editais na API Pública do PNCP (https://pncp.gov.br/api/...).
    """

    def __init__(
        self,
        anexos_dir: Path,
        log_callback: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        self.anexos_dir = anexos_dir
        self.anexos_dir.mkdir(parents=True, exist_ok=True)
        self.log_callback = log_callback
        self.headers = {
            "Accept": "application/json",
            "User-Agent": "SistemaLicitacoes14133/1.0 (Prefeitura Municipal - Consulta Publica PNCP)",
        }

    def _log(self, level: str, message: str) -> None:
        if self.log_callback:
            self.log_callback(level, message)

    async def _download_pncp_attachment(
        self,
        client: httpx.AsyncClient,
        cnpj: str,
        ano: int,
        sequencial: int,
        item_num: int,
        doc_kind: str = "compras",
    ) -> tuple[Optional[str], Optional[str]]:
        """
        Consulta os arquivos vinculados à contratação/contrato no PNCP e baixa o PDF
        comprobatório diretamente para /anexos_pncp/.
        """
        if not settings.pncp_download_pdfs:
            return None, None

        if doc_kind == "contratos":
            list_url = f"{settings.pncp_api_base_url}/orgaos/{cnpj}/contratos/{ano}/{sequencial}/arquivos"
        else:
            list_url = f"{settings.pncp_api_base_url}/orgaos/{cnpj}/compras/{ano}/{sequencial}/arquivos"

        try:
            resp = await client.get(list_url, timeout=settings.pncp_timeout_seconds)
            if resp.status_code != 200:
                return None, None
            arquivos = resp.json()
            if not isinstance(arquivos, list) or not arquivos:
                return None, None

            # Prioritize contract/ata/edital PDF documents
            selected = arquivos[0]
            for arq in arquivos:
                titulo = str(arq.get("titulo") or arq.get("tipoDocumentoNome") or "").lower()
                if any(k in titulo for k in ("contrato", "ata", "termo", "edital", "homolog")):
                    selected = arq
                    break

            seq_doc = selected.get("sequencialDocumento") or selected.get("id") or 1
            download_url = selected.get("url") or f"{list_url}/{seq_doc}"
            titulo_doc = str(selected.get("titulo") or f"{doc_kind}_{cnpj}_{ano}_{sequencial}").strip()
            ext = ".pdf" if not titulo_doc.lower().endswith(".pdf") else ""
            filename = _safe_filename(f"Item{item_num:02d}_PNCP_{cnpj}_{ano}_{sequencial}_{titulo_doc}{ext}")
            target_path = self.anexos_dir / filename

            if target_path.exists() and target_path.stat().st_size > 100:
                return str(target_path), filename

            dl_resp = await client.get(
                download_url,
                headers={"Accept": "application/pdf, application/octet-stream, */*", "User-Agent": self.headers["User-Agent"]},
                follow_redirects=True,
                timeout=settings.pncp_timeout_seconds,
            )
            if dl_resp.status_code == 200 and dl_resp.content and len(dl_resp.content) > 100:
                content_type = dl_resp.headers.get("content-type", "").lower()
                if "zip" in content_type and not filename.endswith(".zip"):
                    filename = filename.replace(".pdf", ".zip")
                    target_path = self.anexos_dir / filename
                target_path.write_bytes(dl_resp.content)
                self._log("info", f"Comprovante PNCP baixado: {filename} ({len(dl_resp.content) // 1024} KB)")
                return str(target_path), filename
        except Exception as exc:
            self._log("warning", f"Não foi possível baixar anexo PNCP ({cnpj}/{ano}/{sequencial}): {exc}")

        return None, None

    async def _search_compras_gov_catmat(
        self,
        client: httpx.AsyncClient,
        item: ItemInput,
    ) -> list[PriceQuote]:
        """Consulta complementar na API oficial Compras.gov.br quando há código CATMAT/CATSER."""
        if not item.codigo_catalogo:
            return []

        quotes: list[PriceQuote] = []
        endpoints = [
            f"{settings.compras_gov_base_url}/modulo-pesquisa-preco/1_consultarMaterial",
            f"{settings.compras_gov_base_url}/modulo-pesquisa-preco/3_consultarServico",
        ]
        for ep in endpoints:
            try:
                resp = await client.get(
                    ep,
                    params={
                        "codigoItemCatalogo": item.codigo_catalogo,
                        "pagina": 1,
                        "tamanhoPagina": settings.pncp_max_quotes_per_item,
                    },
                    timeout=settings.pncp_timeout_seconds,
                )
                if resp.status_code != 200:
                    continue
                payload = resp.json()
                rows = payload.get("resultado") if isinstance(payload, dict) else []
                if not isinstance(rows, list) or not rows:
                    continue

                for row in rows[: settings.pncp_max_quotes_per_item]:
                    val = row.get("precoUnitario") or row.get("valorUnitario")
                    if not val or float(val) <= 0:
                        continue
                    id_compra = row.get("idCompra") or row.get("numeroControlePNCP") or ""
                    quotes.append(
                        PriceQuote(
                            fonte="COMPRAS_GOV",
                            numero_controle_pncp=str(id_compra) if id_compra else None,
                            orgao_nome=str(row.get("nomeOrgao") or row.get("nomeUasg") or "Órgão Federal / Compras.gov.br"),
                            orgao_cnpj=str(row.get("cnpjOrgao") or ""),
                            uf=row.get("estado"),
                            municipio=row.get("municipio"),
                            fornecedor_nome=row.get("nomeFornecedor"),
                            fornecedor_cnpj=row.get("niFornecedor"),
                            descricao_encontrada=str(row.get("descricaoItem") or item.descricao)[:260],
                            unidade_encontrada=row.get("nomeUnidadeFornecimento") or row.get("siglaUnidadeMedida"),
                            valor_unitario=round(float(val), 2),
                            data_referencia=str(row.get("dataResultado") or row.get("dataCompra") or "")[:10],
                            link_auditoria=f"{ep}?codigoItemCatalogo={item.codigo_catalogo}",
                        )
                    )
                if quotes:
                    break
            except Exception as exc:
                self._log("warning", f"Consulta Compras.gov.br (CATMAT {item.codigo_catalogo}) indisponível: {exc}")
        return quotes

    async def _search_pncp_keyword(
        self,
        client: httpx.AsyncClient,
        item: ItemInput,
        alerts: list[str],
    ) -> list[PriceQuote]:
        """
        Consulta real à API pública do PNCP:
        1. Busca contratações/editais por palavras-chave via /api/search/
        2. Para cada contratação encontrada, consulta /api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{seq}/itens
        3. Obtém o preço homologado em .../itens/{num}/resultados (ou estimado se ainda não homologado)
        4. Baixa o PDF oficial do edital/contrato/ata vinculado em .../arquivos
        """
        keywords = _extract_keywords(item.descricao, max_terms=4)
        query = " ".join(keywords) if keywords else item.descricao[:45]
        quotes: list[PriceQuote] = []

        self._log("info", f"Item {item.item}: consultando PNCP por '{query}'...")

        search_items: list[dict] = []
        try:
            resp = await client.get(
                f"{settings.pncp_search_base_url}/",
                params={
                    "q": query,
                    "tipos_documento": "edital",
                    "ordenacao": "-data",
                    "pagina": 1,
                    "tam_pagina": 10,
                },
                timeout=settings.pncp_timeout_seconds,
            )
            if resp.status_code == 200:
                data = resp.json()
                search_items = data.get("items") or data.get("data") or []
            else:
                msg = f"PNCP Search retornou HTTP {resp.status_code} para o item {item.item} ('{query}')."
                self._log("warning", msg)
                alerts.append(msg)
        except httpx.HTTPError as exc:
            msg = f"Falha de conexão com a API do PNCP (search) no item {item.item}: {type(exc).__name__} — {exc}"
            self._log("warning", msg)
            alerts.append(msg)
            # Also try official /api/consulta/v1/contratacoes/publicacao fallback
            search_items = await self._fallback_consulta_v1(client, item, alerts)

        if not search_items:
            return quotes

        for entry in search_items:
            if len(quotes) >= settings.pncp_max_quotes_per_item:
                break

            cnpj = re.sub(r"\D", "", str(entry.get("orgao_cnpj") or entry.get("cnpjOrgao") or ""))
            ano = entry.get("ano") or entry.get("anoCompra")
            seq = entry.get("numero_sequencial") or entry.get("sequencialCompra")
            if not (cnpj and ano and seq):
                continue

            orgao_nome = str(entry.get("orgao_nome") or entry.get("razaoSocialOrgao") or f"Órgão CNPJ {cnpj}")
            uf = entry.get("uf")
            municipio = entry.get("municipio_nome")
            num_controle = entry.get("numero_controle_pncp") or f"{cnpj}-1-{int(seq):06d}/{ano}"
            audit_url = f"https://pncp.gov.br/app/editais/{cnpj}/{ano}/{seq}"

            try:
                itens_url = f"{settings.pncp_api_base_url}/orgaos/{cnpj}/compras/{ano}/{seq}/itens"
                itens_resp = await client.get(
                    itens_url,
                    params={"pagina": 1, "tamanhoPagina": 50},
                    timeout=settings.pncp_timeout_seconds,
                )
                if itens_resp.status_code != 200:
                    continue
                itens_list = itens_resp.json()
                if not isinstance(itens_list, list) or not itens_list:
                    continue

                # Find best matching item inside this procurement
                best_item = None
                best_score = 0.0
                for pncp_it in itens_list:
                    cand_desc = str(pncp_it.get("descricao") or "")
                    if not cand_desc:
                        continue
                    score = _token_similarity(item.descricao, cand_desc)
                    if item.codigo_catalogo and str(pncp_it.get("catalogoCodigoItem") or "") == item.codigo_catalogo:
                        score = 1.0
                    if score > best_score:
                        best_score = score
                        best_item = pncp_it

                if not best_item or best_score < 0.25:
                    continue

                num_item_pncp = best_item.get("numeroItem")
                unit_val = None
                fornecedor_nome = None
                fornecedor_cnpj = None
                data_ref = str(entry.get("data_publicacao_pncp") or "")[:10]
                fonte_tag = "PNCP_COMPRA"

                # Try homologated result first (real contracted/awarded price!)
                if num_item_pncp is not None:
                    res_url = f"{itens_url}/{num_item_pncp}/resultados"
                    try:
                        res_resp = await client.get(res_url, timeout=settings.pncp_timeout_seconds)
                        if res_resp.status_code == 200:
                            resultados = res_resp.json()
                            if isinstance(resultados, list) and resultados:
                                r0 = resultados[0]
                                v_hom = r0.get("valorUnitarioHomologado")
                                if v_hom and float(v_hom) > 0:
                                    unit_val = float(v_hom)
                                    fornecedor_nome = r0.get("nomeRazaoSocialFornecedor")
                                    fornecedor_cnpj = r0.get("niFornecedor")
                                    if r0.get("dataResultado"):
                                        data_ref = str(r0.get("dataResultado"))[:10]
                                    fonte_tag = "PNCP_HOMOLOGADO"
                    except Exception:
                        pass

                # Fallback to estimated unit value published on PNCP edital
                if unit_val is None:
                    v_est = best_item.get("valorUnitarioEstimado")
                    if v_est and float(v_est) > 0:
                        unit_val = float(v_est)
                        fonte_tag = "PNCP_EDITAL"

                if not unit_val or unit_val <= 0:
                    continue

                # Download PDF proof from PNCP
                local_pdf, pdf_name = await self._download_pncp_attachment(
                    client, cnpj, int(ano), int(seq), item.item, doc_kind="compras"
                )

                quotes.append(
                    PriceQuote(
                        fonte=fonte_tag,
                        numero_controle_pncp=str(num_controle),
                        orgao_nome=orgao_nome,
                        orgao_cnpj=cnpj,
                        uf=uf,
                        municipio=municipio,
                        fornecedor_nome=fornecedor_nome,
                        fornecedor_cnpj=fornecedor_cnpj,
                        descricao_encontrada=str(best_item.get("descricao") or "")[:260],
                        unidade_encontrada=best_item.get("unidadeMedida"),
                        valor_unitario=round(unit_val, 2),
                        data_referencia=data_ref or datetime.now().strftime("%Y-%m-%d"),
                        link_auditoria=audit_url,
                        anexo_pdf_local=local_pdf,
                        anexo_pdf_nome=pdf_name,
                    )
                )
            except Exception as exc:
                self._log("warning", f"Erro ao consultar itens PNCP ({cnpj}/{ano}/{seq}): {exc}")
                continue

        return quotes

    async def _fallback_consulta_v1(
        self,
        client: httpx.AsyncClient,
        item: ItemInput,
        alerts: list[str],
    ) -> list[dict]:
        """Fallback oficial via /api/consulta/v1/contratacoes/publicacao nos últimos 30 dias."""
        end_dt = datetime.now()
        start_dt = end_dt - timedelta(days=30)
        try:
            resp = await client.get(
                f"{settings.pncp_consulta_base_url}/contratacoes/publicacao",
                params={
                    "dataInicial": start_dt.strftime("%Y%m%d"),
                    "dataFinal": end_dt.strftime("%Y%m%d"),
                    "codigoModalidadeContratacao": 6,  # Pregão Eletrônico
                    "pagina": 1,
                    "tamanhoPagina": 15,
                },
                timeout=settings.pncp_timeout_seconds,
            )
            if resp.status_code != 200:
                return []
            payload = resp.json()
            data = payload.get("data") or []
            matched = []
            for row in data:
                obj = str(row.get("objetoCompra") or "")
                if _token_similarity(item.descricao, obj) >= 0.25:
                    orgao = row.get("orgaoEntidade") or {}
                    matched.append(
                        {
                            "orgao_cnpj": orgao.get("cnpj"),
                            "orgao_nome": orgao.get("razaoSocial"),
                            "ano": row.get("anoCompra"),
                            "numero_sequencial": row.get("sequencialCompra"),
                            "numero_controle_pncp": row.get("numeroControlePNCP"),
                            "data_publicacao_pncp": row.get("dataPublicacaoPncp"),
                            "uf": (row.get("unidadeOrgao") or {}).get("ufSigla"),
                            "municipio_nome": (row.get("unidadeOrgao") or {}).get("municipioNome"),
                        }
                    )
            return matched
        except Exception as exc:
            alerts.append(f"Endpoint /api/consulta/v1/contratacoes/publicacao inacessível: {type(exc).__name__}")
            return []

    async def research_items(
        self,
        items: list[ItemInput],
        manual_quotes: Optional[list[ManualQuoteInput]] = None,
    ) -> PricingSummary:
        """
        Executa pesquisa real de preços no PNCP para cada item, aplica saneamento estatístico
        e agrega cotações manuais fornecidas explicitamente pelo usuário.
        """
        manual_by_item: dict[int, list[PriceQuote]] = {}
        for mq in manual_quotes or []:
            manual_by_item.setdefault(mq.item_numero, []).append(
                PriceQuote(
                    fonte="COTACAO_MANUAL",
                    orgao_nome=mq.orgao_ou_fonte,
                    fornecedor_nome=mq.fornecedor_nome,
                    fornecedor_cnpj=mq.fornecedor_cnpj,
                    descricao_encontrada=mq.observacao or "Cotação manual auditada pelo setor demandante",
                    valor_unitario=round(mq.valor_unitario, 2),
                    data_referencia=mq.data_referencia,
                    link_auditoria=mq.link_auditoria or "Orçamento físico/digital anexado aos autos",
                )
            )

        results: list[ItemPricingResult] = []
        alerts: list[str] = []
        downloaded_attachments: list[dict] = []

        async with httpx.AsyncClient(headers=self.headers, follow_redirects=True) as client:
            for item in items:
                pncp_quotes: list[PriceQuote] = []
                # 1. Optional Compras.gov.br CATMAT/CATSER lookup
                if item.codigo_catalogo:
                    pncp_quotes.extend(await self._search_compras_gov_catmat(client, item))
                # 2. PNCP keyword + item result + PDF download lookup
                if len(pncp_quotes) < settings.pncp_max_quotes_per_item:
                    pncp_quotes.extend(await self._search_pncp_keyword(client, item, alerts))

                # Combine real PNCP quotes with any explicit user manual quotes
                combined = pncp_quotes + manual_by_item.get(item.item, [])
                item_res = sanitize_and_calculate_statistics(item, combined)
                results.append(item_res)

                for q in item_res.cotacoes:
                    if q.anexo_pdf_nome:
                        downloaded_attachments.append(
                            {
                                "item": item.item,
                                "filename": q.anexo_pdf_nome,
                                "local_path": q.anexo_pdf_local,
                                "orgao": q.orgao_nome,
                                "numero_controle_pncp": q.numero_controle_pncp,
                                "link_auditoria": q.link_auditoria,
                            }
                        )

                if item_res.status == "PENDENTE_COTACAO_MANUAL":
                    self._log(
                        "warning",
                        f"Item {item.item} ({item.descricao[:45]}): sem cotações na API PNCP — "
                        "aguardando cotação manual (Regra Anti-Alucinação).",
                    )
                else:
                    self._log(
                        "success",
                        f"Item {item.item}: {item_res.total_amostras_validas} cotação(ões) válida(s), "
                        f"Ref. = R$ {item_res.preco_unitario_referencia:,.2f} ({item_res.metodo_escolhido}).",
                    )

        # Deduplicate alerts preserving order
        unique_alerts = list(dict.fromkeys(alerts))
        total_global = round(sum(r.preco_total_estimado for r in results), 2)

        return PricingSummary(
            itens=results,
            valor_global_estimado=total_global,
            itens_cotados_pncp=sum(1 for r in results if r.status in {"COTADO_PNCP", "COTADO_MISTO"}),
            itens_cotados_manual=sum(1 for r in results if r.status == "COTADO_MANUAL"),
            itens_pendentes=sum(1 for r in results if r.status == "PENDENTE_COTACAO_MANUAL"),
            anexos_baixados=downloaded_attachments,
            alertas_pncp=unique_alerts,
            data_pesquisa=datetime.now().strftime("%d/%m/%Y %H:%M"),
        )
