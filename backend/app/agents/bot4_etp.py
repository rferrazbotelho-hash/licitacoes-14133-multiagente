from __future__ import annotations

from typing import Callable

from app.agents.base import BaseSpecialistBot
from app.docx_builder import format_brl, format_qty
from app.llm_helper import enrich_legal_prose
from app.models import ProcessState


class Bot4ETP(BaseSpecialistBot):
    bot_id = 4
    bot_key = "etp"
    title = "Estudo Técnico Preliminar (ETP)"
    legal_basis = "Art. 18, § 1º da Lei nº 14.133/2021"
    filename = "04_ETP_Estudo_Tecnico_Preliminar.docx"

    async def run(
        self,
        state: ProcessState,
        log: Callable[[str, str], None],
    ) -> tuple[list[dict], str, list[str]]:
        log("info", "Acionando Bot 4 — Elaborando Estudo Técnico Preliminar (Art. 18, § 1º, Lei 14.133/2021)...")
        builder = self.create_builder(state)
        prof = state.profile
        params = state.params
        objeto = state.objeto_consolidado
        pricing = state.pricing
        valor_global = pricing.valor_global_estimado if pricing else 0.0
        dfd_ctx = state.shared_context.get("dfd", {})

        builder.add_document_title(
            title="Estudo Técnico Preliminar — ETP",
            subtitle=f"Processo Administrativo nº {params.numero_processo} — {params.modalidade}",
            legal_basis=f"Fundamentação Legal: {self.legal_basis} (Incisos I a XIII)",
        )

        # 1. Descrição da Necessidade (Art. 18, § 1º, I)
        builder.add_heading("1. Descrição da Necessidade da Contratação (Art. 18, § 1º, I)")
        need_base = (
            dfd_ctx.get("justificativa")
            or f"A contratação de {objeto} é indispensável para assegurar o pleno funcionamento da "
            f"{prof.secretaria_demandante} da {prof.prefeitura_nome}."
        )
        need_text = await enrich_legal_prose(
            "Necessidade da Contratação no ETP",
            need_base,
            f"Processo {params.numero_processo}, {len(state.items)} itens, valor {format_brl(valor_global)}",
        )
        builder.add_paragraph(need_text)

        # 2. Alinhamento ao PCA (Art. 18, § 1º, II)
        builder.add_heading("2. Demonstração da Previsão no Plano de Contratações Anual (Art. 18, § 1º, II)")
        builder.add_paragraph(
            f"A demanda está contemplada no planejamento de compras do exercício financeiro de "
            f"{params.exercicio_financeiro} da {prof.prefeitura_nome}, guardando compatibilidade com o "
            f"Plano de Contratações Anual (PCA), com a Lei Orçamentária Anual (LOA) e com as metas "
            f"institucionais da {prof.secretaria_demandante}."
        )

        # 3. Requisitos da Contratação (Art. 18, § 1º, III)
        builder.add_heading("3. Requisitos da Contratação (Art. 18, § 1º, III)")
        builder.add_bullet_list(
            [
                "Conformidade integral às especificações técnicas, unidades de medida e padrões mínimos de qualidade estabelecidos na tabela de itens.",
                "Atendimento rigoroso às normas técnicas da ABNT, INMETRO, ANVISA ou órgãos reguladores pertinentes ao objeto.",
                f"Prazo máximo de entrega/execução de até {params.prazo_entrega_dias} dias úteis contados do recebimento da Ordem de Fornecimento/Serviço.",
                "Garantia legal mínima prevista no Código de Defesa do Consumidor (Lei nº 8.078/1990) ou prazo superior ofertado pelo fabricante, sem ônus adicional à Administração.",
                "Regularidade jurídica, fiscal, social, trabalhista e econômico-financeira da contratada (Arts. 62 a 70 da Lei nº 14.133/2021).",
                "Vedação à subcontratação total do objeto, garantindo responsabilidade direta da contratada perante o Município.",
            ]
        )

        # 4. Estimativa das Quantidades (Art. 18, § 1º, IV)
        builder.add_heading("4. Estimativa das Quantidades a Serem Contratadas (Art. 18, § 1º, IV)")
        builder.add_paragraph(
            f"As quantidades estimadas para os {len(state.items)} item(ns) constantes do DFD refletem a "
            f"demanda consolidada da {prof.secretaria_demandante} para o período de {params.vigencia_meses} meses, "
            f"calculada a partir da série histórica de consumo e das necessidades operacionais projetadas."
        )

        # 5. Levantamento de Mercado (Art. 18, § 1º, V) — usando dados reais do Bot 2
        builder.add_heading("5. Levantamento de Mercado e Análise das Alternativas (Art. 18, § 1º, V)")
        if pricing:
            orgaos_sample = sorted(
                {
                    q.orgao_nome
                    for item_r in pricing.itens
                    for q in item_r.cotacoes
                    if not q.descartado_outlier
                }
            )[:6]
            orgaos_str = ", ".join(orgaos_sample) if orgaos_sample else "pesquisa em andamento no PNCP/fornecedores locais"
            builder.add_paragraph(
                f"Em atendimento ao art. 18, § 1º, inciso V, realizou-se levantamento de mercado real "
                f"junto ao Portal Nacional de Contratações Públicas (PNCP) e demais fontes oficiais "
                f"(Bot 2 — Peça 02). Foram consolidados {pricing.itens_cotados_pncp} item(ns) com "
                f"referências oficiais do PNCP, {pricing.itens_cotados_manual} item(ns) via cotações "
                f"manuais auditadas e {len(pricing.anexos_baixados)} comprovante(s) documental(is) "
                f"arquivados na pasta /anexos_pncp/. Entre os entes/fontes consultados destacam-se: {orgaos_str}."
            )
        builder.add_paragraph(
            f"A análise comparativa das soluções disponíveis no mercado demonstrou que a contratação via "
            f"{params.modalidade}, sob o critério de {params.criterio_julgamento}, é a alternativa mais "
            f"vantajosa, transparente e competitiva para a Administração Municipal, permitindo ampla "
            f"participação de fornecedores qualificados e observância do tratamento favorecido às ME/EPP "
            f"(Lei Complementar nº 123/2006)."
        )

        # 6. Estimativa do Valor da Contratação (Art. 18, § 1º, VI) — exatamente os totais do Bot 2
        builder.add_heading("6. Estimativa do Valor da Contratação (Art. 18, § 1º, VI)")
        builder.add_paragraph(
            "Os valores abaixo reproduzem fielmente o Mapa Comparativo de Preços saneado (Peça 02), "
            "mantendo integral rastreabilidade contábil e documental:"
        )
        headers = ["Item", "Descrição", "Unid.", "Qtd.", "Valor Unit. Ref.", "Valor Total Estimado"]
        rows: list[list[str]] = []
        if pricing:
            for r in pricing.itens:
                rows.append(
                    [
                        str(r.item),
                        r.descricao,
                        r.unidade,
                        format_qty(r.quantidade),
                        format_brl(r.preco_unitario_referencia) if r.preco_unitario_referencia > 0 else "PENDENTE",
                        format_brl(r.preco_total_estimado) if r.preco_total_estimado > 0 else "PENDENTE",
                    ]
                )
        else:
            for it in state.items:
                rows.append([str(it.item), it.descricao, it.unidade, format_qty(it.quantidade), "PENDENTE", "PENDENTE"])
        rows.append(["", "VALOR GLOBAL ESTIMADO DA CONTRATAÇÃO", "", "", "TOTAL:", format_brl(valor_global)])
        builder.add_table(
            headers=headers,
            rows=rows,
            col_widths_ratio=[0.8, 4.4, 1.0, 1.1, 1.6, 1.8],
            alignments=["center", "left", "center", "right", "right", "right"],
            highlight_last_row=True,
        )

        # 7. Descrição da Solução como um Todo (Art. 18, § 1º, VII)
        builder.add_heading("7. Descrição da Solução como um Todo (Art. 18, § 1º, VII)")
        builder.add_paragraph(
            f"A solução consiste na contratação integral de {objeto}, abrangendo o fornecimento/execução "
            f"em conformidade com as especificações técnicas do Termo de Referência, entrega nos locais "
            f"designados pela {prof.secretaria_demandante}, acondicionamento adequado, garantia legal e "
            f"substituição imediata de itens que apresentem vícios ou desconformidades, assegurando o ciclo "
            f"completo de atendimento sem custos ocultos ao erário municipal."
        )

        # 8. Justificativa para Parcelamento ou Não (Art. 18, § 1º, VIII)
        builder.add_heading("8. Justificativa para o Parcelamento ou Não da Solução (Art. 18, § 1º, VIII)")
        por_item = "item" in params.criterio_julgamento.lower()
        if por_item:
            builder.add_paragraph(
                "Em consonância com a regra geral do art. 40, inciso V, alínea 'b', da Lei nº 14.133/2021 e "
                "com a Súmula nº 247 do Tribunal de Contas da União (TCU), opta-se pelo PARCELAMENTO do objeto "
                "em itens autônomos (critério de julgamento: Menor Preço por Item), por ser técnica e "
                "economicamente viável. O parcelamento amplia a competitividade, viabiliza a participação de "
                "fornecedores especializados e microempresas/empresas de pequeno porte (LC nº 123/2006) e "
                "potencializa a obtenção de propostas mais vantajosas."
            )
        else:
            builder.add_paragraph(
                f"Considerando o critério selecionado ({params.criterio_julgamento}), justifica-se o "
                f"agrupamento/não parcelamento dos itens em razão da interdependência técnica, operacional "
                f"e logística da solução, buscando ganho de economia de escala, padronização executiva e "
                f"redução do risco de incompatibilidade entre fornecedores distintos, nos termos do art. 40, "
                f"§ 3º, da Lei nº 14.133/2021."
            )

        # 9. Resultados Pretendidos (Art. 18, § 1º, IX)
        builder.add_heading("9. Demonstrativo dos Resultados Pretendidos (Art. 18, § 1º, IX)")
        builder.add_bullet_list(
            [
                "Economicidade: contratação por valores compatíveis ou inferiores aos preços públicos saneados no PNCP.",
                "Eficiência operacional: atendimento tempestivo das demandas da unidade requisitante, eliminando interrupções.",
                "Qualidade e rastreabilidade: recebimento técnico padronizado com fiscalização contratual formalizada.",
                "Transparência e controle social: divulgação integral no PNCP desde o edital até a execução contratual.",
            ]
        )

        # 10. Providências Prévias e Contratações Correlatas (Art. 18, § 1º, X e XI)
        builder.add_heading("10. Providências Prévias e Contratações Correlatas/Interdependentes (Art. 18, § 1º, X e XI)")
        builder.add_paragraph(
            f"Providências Prévias: A {prof.secretaria_demandante} deverá designar formalmente o Gestor e "
            f"o Fiscal do Contrato antes do início da execução (art. 117 da Lei nº 14.133/2021) e preparar "
            f"o local de recebimento/almoxarifado para conferência quantitativa e qualitativa."
        )
        builder.add_paragraph(
            "Contratações Correlatas ou Interdependentes: Não foram identificadas contratações interdependentes "
            "que inviabilizem a execução autônoma do presente objeto; eventuais contratos vigentes de natureza "
            "similar serão encerrados ou compatibilizados pela Secretaria Demandante para evitar sobreposição."
        )

        # 11. Impactos Ambientais e Sustentabilidade (Art. 18, § 1º, XII)
        builder.add_heading("11. Possíveis Impactos Ambientais e Critérios de Sustentabilidade (Art. 18, § 1º, XII)")
        builder.add_paragraph(
            "Em atendimento ao art. 11, inciso IV, e art. 18, § 1º, inciso XII, da Lei nº 14.133/2021 "
            "(promoção do desenvolvimento nacional sustentável), a contratada deverá adotar boas práticas de "
            "sustentabilidade ambiental, priorizando produtos com menor impacto ecológico, embalagens "
            "recicláveis ou retornáveis, destinação ambientalmente adequada de resíduos (logística reversa, "
            "quando aplicável — Lei nº 12.305/2010) e observância das normas de segurança do trabalho."
        )

        # 12. Posicionamento Conclusivo sobre a Viabilidade (Art. 18, § 1º, XIII)
        builder.add_heading("12. Posicionamento Conclusivo sobre a Adequação e Viabilidade (Art. 18, § 1º, XIII)")
        viabilidade_obs = (
            "RESSALVA OPERACIONAL: A viabilidade orçamentária final fica condicionada à complementação "
            "das cotações manuais dos itens pendentes na Peça 02 e à certidão de dotação contábil."
            if (pricing and pricing.itens_pendentes > 0)
            else "Os preços referenciais encontram-se devidamente saneados e auditados conforme o art. 23 da Lei nº 14.133/2021."
        )
        builder.add_callout_box(
            title="DECLARAÇÃO CONCLUSIVA DE VIABILIDADE",
            text=(
                f"Com fundamento nos estudos técnicos, mercadológicos e econômicos apresentados neste ETP, "
                f"a Equipe de Planejamento DECLARA VIÁVEL E ADEQUADA a contratação pretendida, na modalidade "
                f"{params.modalidade} ({params.criterio_julgamento}), pelo valor global estimado de "
                f"{format_brl(valor_global)}. {viabilidade_obs}"
            ),
            alert=bool(pricing and pricing.itens_pendentes > 0),
        )

        builder.add_signature_block(
            [
                (prof.agente_contratacao_nome, f"{prof.agente_contratacao_cargo} — Equipe de Planejamento"),
                (prof.secretario_nome, f"{prof.secretario_cargo} — Aprovação do ETP"),
            ]
        )

        out_path = self.output_path(state)
        builder.save(out_path)

        state.shared_context["etp"] = {
            "viabilidade": "VIÁVEL",
            "parcelamento": "POR ITEM" if por_item else "AGRUPADO/GLOBAL",
            "valor_global_estimado": valor_global,
        }

        summary = (
            f"ETP completo (12 seções — Art. 18, § 1º, I a XIII) com levantamento de mercado real do Bot 2, "
            f"estimativa consolidada de {format_brl(valor_global)} e declaração conclusiva de viabilidade."
        )
        log("success", f"Bot 4 concluído: {self.filename} gerado com sucesso.")
        return builder.preview_sections, summary, []
