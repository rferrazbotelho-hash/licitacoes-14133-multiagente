from __future__ import annotations

from typing import Callable, Optional

from app.agents.base import BaseSpecialistBot
from app.docx_builder import format_brl, format_qty
from app.models import ManualQuoteInput, PricingSummary, ProcessState
from app.pncp_client import PNCPClient
from app.storage import storage


class Bot2PesquisaPrecos(BaseSpecialistBot):
    bot_id = 2
    bot_key = "pesquisa_precos"
    title = "Mapa de Preços e Relatório de Pesquisa (PNCP)"
    legal_basis = "Art. 23 da Lei nº 14.133/2021 e IN SEGES/ME nº 65/2021"
    filename = "02_Mapa_de_Precos_e_Relatorio_Pesquisa.docx"

    async def run(
        self,
        state: ProcessState,
        log: Callable[[str, str], None],
        manual_quotes: Optional[list[ManualQuoteInput]] = None,
        existing_pricing: Optional[PricingSummary] = None,
    ) -> tuple[list[dict], str, list[str]]:
        log("info", "Acionando Bot 2 — Consulta oficial à API Pública do PNCP (Regra Anti-Alucinação ativa)...")
        anexos_dir = storage.get_anexos_dir(state.process_id)

        if existing_pricing is not None:
            pricing = existing_pricing
            log("info", "Utilizando pesquisa de preços recalculada com cotações validadas/manuais.")
        else:
            pncp = PNCPClient(anexos_dir=anexos_dir, log_callback=log)
            pricing = await pncp.research_items(state.items, manual_quotes=manual_quotes)

        state.pricing = pricing
        warnings: list[str] = []

        if pricing.itens_pendentes > 0:
            warnings.append(
                f"{pricing.itens_pendentes} item(ns) sem cotação retornada pelo PNCP. "
                "Nenhum preço foi inventado — utilize a aba 'Cotação Manual (Fallback)' para inserir "
                "orçamentos reais e recalcular todo o processo."
            )
        if pricing.alertas_pncp:
            warnings.extend(pricing.alertas_pncp[:3])

        builder = self.create_builder(state)
        prof = state.profile
        params = state.params

        builder.add_document_title(
            title="Relatório Técnico de Pesquisa de Preços e Mapa Comparativo",
            subtitle=f"Processo Administrativo nº {params.numero_processo} — {params.modalidade}",
            legal_basis=f"Fundamentação Legal: {self.legal_basis}",
        )

        # 1. Metodologia e Governança Anti-Alucinação
        builder.add_heading("1. Metodologia Aplicada e Conformidade Legal")
        builder.add_paragraph(
            "A presente pesquisa de preços foi elaborada em observância rigorosa ao art. 23, § 1º, "
            "da Lei nº 14.133/2021 e à Instrução Normativa SEGES/ME nº 65/2021, priorizando os parâmetros "
            "oficiais do Portal Nacional de Contratações Públicas (PNCP) — incisos I e II do art. 5º da "
            "IN SEGES/ME nº 65/2021 — mediante consulta automatizada à API pública oficial "
            "(https://pncp.gov.br/api/consulta/v1 e /api/pncp/v1)."
        )
        builder.add_paragraph(
            "Tratamento Estatístico e Saneamento de Outliers: Para cada item pesquisado, foram calculados "
            "a média aritmética bruta, o desvio padrão amostral (σ) e o coeficiente de variação (CV = σ / μ × 100%). "
            "Amostras discrepantes (inexequíveis ou excessivamente elevadas) foram identificadas e expurgadas "
            "via Intervalo Interquartil (1,5 × IQR) e desvio superior a ±2σ. Nas amostras saneadas homogêneas "
            "(CV ≤ 25%), adotou-se a Média Saneada; nas amostras heterogêneas (CV > 25%), adotou-se a Mediana "
            "Saneada como preço unitário de referência."
        )

        builder.add_callout_box(
            title="Cláusula de Integridade e Auditoria (Regra Anti-Alucinação)",
            text=(
                "Todos os preços constantes deste relatório provêm exclusivamente de registros reais consultados "
                "na API do PNCP/Compras.gov.br ou de cotações manuais formalmente inseridas e identificadas "
                "pelo servidor responsável. Itens sem retorno automático permanecem sinalizados como "
                "'PENDENTE DE COTAÇÃO MANUAL' até inserção de proposta auditável."
            ),
            alert=(pricing.itens_pendentes > 0),
        )

        # 2. Resumo Executivo da Pesquisa
        builder.add_heading("2. Resumo Consolidado da Pesquisa de Mercado")
        builder.add_key_value_table(
            [
                ("Data/Hora da Consulta Oficial", pricing.data_pesquisa),
                ("Total de Itens Pesquisados", str(len(pricing.itens))),
                ("Itens Cotados via PNCP / Compras.gov.br", str(pricing.itens_cotados_pncp)),
                ("Itens Cotados via Fallback Manual", str(pricing.itens_cotados_manual)),
                ("Itens Pendentes de Cotação Manual", str(pricing.itens_pendentes)),
                ("Comprovantes PDF Baixados (/anexos_pncp)", str(len(pricing.anexos_baixados))),
                (
                    "Valor Global Estimado da Contratação",
                    format_brl(pricing.valor_global_estimado)
                    + (" (PARCIAL — há itens pendentes)" if pricing.itens_pendentes > 0 else " (CONSOLIDADO)"),
                ),
            ]
        )

        # 3. Quebra de Seção Automática para PAISAGEM (Tabela Extensa do Mapa de Preços)
        builder.begin_landscape_section()

        builder.add_heading("3. Mapa Comparativo de Preços e Saneamento Estatístico (A4 Paisagem)")
        builder.add_paragraph(
            "A tabela a seguir consolida o saneamento estatístico de cada item, apresentando o número de "
            "amostras coletadas, outliers expurgados, desvio padrão, coeficiente de variação (CV%), "
            "critério adotado e valores unitário e total de referência:"
        )

        map_headers = [
            "Item",
            "Descrição do Item",
            "Unid.",
            "Qtd.",
            "Amostras\n(Vál./Br.)",
            "Média\nSaneada",
            "Mediana\nSaneada",
            "Desvio\nPadrão",
            "CV (%)",
            "Critério / Status",
            "Valor Unit.\nRef.",
            "Valor Total\nEstimado",
        ]
        map_rows: list[list[str]] = []
        for r in pricing.itens:
            status_txt = (
                "PENDENTE MANUAL"
                if r.status == "PENDENTE_COTACAO_MANUAL"
                else ("Média Saneada" if (r.coeficiente_variacao_pct or 0) <= 25 else "Mediana Saneada")
            )
            if r.total_amostras_validas == 1:
                status_txt = "Preço Único"
            map_rows.append(
                [
                    str(r.item),
                    r.descricao,
                    r.unidade,
                    format_qty(r.quantidade),
                    f"{r.total_amostras_validas}/{r.total_amostras_brutas}",
                    format_brl(r.media_saneada) if r.media_saneada else "—",
                    format_brl(r.mediana_saneada) if r.mediana_saneada else "—",
                    format_brl(r.desvio_padrao) if r.desvio_padrao is not None else "—",
                    f"{r.coeficiente_variacao_pct:.2f}%" if r.coeficiente_variacao_pct is not None else "—",
                    status_txt,
                    format_brl(r.preco_unitario_referencia) if r.preco_unitario_referencia > 0 else "PENDENTE",
                    format_brl(r.preco_total_estimado) if r.preco_total_estimado > 0 else "PENDENTE",
                ]
            )
        map_rows.append(
            [
                "",
                "VALOR GLOBAL ESTIMADO DA CONTRATAÇÃO",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "",
                "TOTAL:",
                format_brl(pricing.valor_global_estimado),
            ]
        )
        builder.add_table(
            headers=map_headers,
            rows=map_rows,
            col_widths_ratio=[0.6, 3.6, 0.7, 0.8, 0.9, 1.1, 1.1, 1.0, 0.8, 1.5, 1.2, 1.4],
            alignments=[
                "center", "left", "center", "right", "center",
                "right", "right", "right", "right", "center", "right", "right",
            ],
            font_size_pt=8.5,
            highlight_last_row=True,
        )

        # 4. Detalhamento Individual das Cotações e Links de Auditoria PNCP
        builder.add_heading("4. Detalhamento das Fontes Coletadas e Trilha de Auditoria (PNCP)")
        detail_headers = [
            "Item",
            "Fonte / Nº Controle PNCP",
            "Órgão / Fornecedor",
            "Data",
            "Valor Unit.",
            "Situação Estatística",
            "Link de Auditoria / Anexo Local",
        ]
        detail_rows: list[list[str]] = []
        for r in pricing.itens:
            if not r.cotacoes:
                detail_rows.append(
                    [
                        str(r.item),
                        "SEM RETORNO PNCP",
                        "Aguardando cotação manual auditável",
                        pricing.data_pesquisa[:10],
                        "PENDENTE",
                        "Pendente de cotação",
                        "N/A — Inserir comprovante no fallback",
                    ]
                )
            else:
                for q in r.cotacoes:
                    sit = f"DESCARTADO: {q.motivo_descarte}" if q.descartado_outlier else "VÁLIDA"
                    org_forn = q.orgao_nome
                    if q.fornecedor_nome:
                        org_forn += f" | Forn.: {q.fornecedor_nome}"
                    link_txt = q.link_auditoria or "—"
                    if q.anexo_pdf_nome:
                        link_txt += f"\nAnexo: /anexos_pncp/{q.anexo_pdf_nome}"
                    detail_rows.append(
                        [
                            str(r.item),
                            f"{q.fonte}\n{q.numero_controle_pncp or ''}".strip(),
                            org_forn,
                            q.data_referencia or "—",
                            format_brl(q.valor_unitario),
                            sit,
                            link_txt,
                        ]
                    )

        builder.add_table(
            headers=detail_headers,
            rows=detail_rows,
            col_widths_ratio=[0.6, 2.2, 3.0, 1.0, 1.2, 2.0, 3.2],
            alignments=["center", "left", "left", "center", "right", "left", "left"],
            font_size_pt=8.0,
        )

        # Retorna à orientação RETRATO para notas finais e assinaturas
        builder.end_landscape_section()

        builder.add_heading("5. Relação de Comprovantes Arquivados na Pasta /anexos_pncp/")
        if pricing.anexos_baixados:
            builder.add_bullet_list(
                [
                    f"Item {a['item']} — Arquivo: {a['filename']} | Órgão: {a['orgao']} | Controle PNCP: {a.get('numero_controle_pncp') or 'N/A'}"
                    for a in pricing.anexos_baixados
                ]
            )
        else:
            builder.add_paragraph(
                "Nenhum arquivo PDF externo pôde ser baixado automaticamente do PNCP nesta execução. "
                "Quando houver cotações manuais ou anexos locais, os comprovantes deverão ser juntados na "
                "pasta /anexos_pncp/ antes da aprovação jurídica."
            )

        if pricing.alertas_pncp:
            builder.add_heading("6. Registro de Ocorrências Técnicas da Consulta PNCP")
            builder.add_bullet_list(pricing.alertas_pncp)

        builder.add_heading("7. Declaração de Responsabilidade pela Pesquisa de Preços")
        builder.add_paragraph(
            "Certifica-se, para os devidos fins legais (art. 23 da Lei nº 14.133/2021 e art. 3º da "
            "IN SEGES/ME nº 65/2021), que a presente pesquisa de preços retrata fielmente os dados obtidos "
            "nas fontes indicadas, encontrando-se apta a subsidiar a estimativa de valor do Estudo Técnico "
            "Preliminar (ETP), do Termo de Referência (TR) e da reserva orçamentária."
        )

        builder.add_signature_block(
            [
                (prof.agente_contratacao_nome, f"{prof.agente_contratacao_cargo} — Responsável pela Pesquisa"),
                (prof.secretario_nome, f"{prof.secretario_cargo} — Ciência e Aprovação"),
            ]
        )

        out_path = self.output_path(state)
        builder.save(out_path)

        state.shared_context["pesquisa_precos"] = {
            "valor_global_estimado": pricing.valor_global_estimado,
            "itens_cotados_pncp": pricing.itens_cotados_pncp,
            "itens_cotados_manual": pricing.itens_cotados_manual,
            "itens_pendentes": pricing.itens_pendentes,
            "total_anexos_pncp": len(pricing.anexos_baixados),
        }

        summary = (
            f"Mapa de Preços gerado (Paisagem A4): {pricing.itens_cotados_pncp} item(ns) via PNCP, "
            f"{pricing.itens_cotados_manual} manual(is), {pricing.itens_pendentes} pendente(s). "
            f"Valor Global Estimado: {format_brl(pricing.valor_global_estimado)}."
        )
        log("success", f"Bot 2 concluído: {self.filename} gerado com sucesso.")
        return builder.preview_sections, summary, warnings
