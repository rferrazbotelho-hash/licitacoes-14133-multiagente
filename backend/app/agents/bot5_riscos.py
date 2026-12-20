from __future__ import annotations

from typing import Callable

from app.agents.base import BaseSpecialistBot
from app.docx_builder import format_brl
from app.models import ProcessState


class Bot5MapaRiscos(BaseSpecialistBot):
    bot_id = 5
    bot_key = "mapa_riscos"
    title = "Mapa de Gerenciamento de Riscos"
    legal_basis = "Art. 18, X da Lei nº 14.133/2021"
    filename = "05_Mapa_Gerenciamento_Riscos.docx"

    async def run(
        self,
        state: ProcessState,
        log: Callable[[str, str], None],
    ) -> tuple[list[dict], str, list[str]]:
        log("info", "Acionando Bot 5 — Elaborando Mapa de Gerenciamento de Riscos (Art. 18, X — Paisagem A4)...")
        builder = self.create_builder(state)
        prof = state.profile
        params = state.params
        valor_global = state.pricing.valor_global_estimado if state.pricing else 0.0
        tem_pendentes = bool(state.pricing and state.pricing.itens_pendentes > 0)

        builder.add_document_title(
            title="Mapa de Gerenciamento de Riscos da Contratação",
            subtitle=f"Processo Administrativo nº {params.numero_processo} — {params.modalidade}",
            legal_basis=f"Fundamentação Legal: {self.legal_basis} (Matriz de Riscos e Controles Internos)",
        )

        builder.add_heading("1. Identificação do Processo e Escopo da Gestão de Riscos")
        builder.add_key_value_table(
            [
                ("Objeto", state.objeto_consolidado),
                ("Secretaria Demandante", prof.secretaria_demandante),
                ("Valor Global Estimado", format_brl(valor_global)),
                ("Escala de Probabilidade / Impacto", "Baixa (1) | Média (2) | Alta (3)  —  Nível: Baixo, Médio, Alto ou Crítico"),
            ]
        )

        builder.add_paragraph(
            "O presente Mapa de Gerenciamento de Riscos analisa sistematicamente os eventos incertos "
            "capazes de comprometer os objetivos da contratação nas três macrofases do ciclo licitatório "
            "(Planejamento, Seleção do Fornecedor e Gestão Contratual), estabelecendo ações preventivas, "
            "ações de contingência e responsáveis designados, conforme o art. 18, inciso X, e art. 169 "
            "da Lei nº 14.133/2021."
        )

        # Quebra de Seção Automática para PAISAGEM para a Matriz Extensa de Riscos
        builder.begin_landscape_section()
        builder.add_heading("2. Matriz Estruturada de Gerenciamento de Riscos (A4 Paisagem)")

        risk_rows = [
            # FASE 1 — PLANEJAMENTO
            [
                "R-01",
                "Planejamento",
                "Especificação deficiente, restritiva ou imprecisa dos itens no DFD/TR",
                "Média",
                "Alto",
                "Impugnação do edital, direcionamento indevido, atraso no certame ou aquisição de bens inadequados.",
                "Revisão técnica detalhada das especificações pela Secretaria Demandante com uso de descrições objetivas e padronizadas (CATMAT/CATSER).",
                "Retificação imediata do TR/Edital com republicação no PNCP e reabertura do prazo legal (Art. 55, § 1º).",
                f"{prof.secretario_nome} ({prof.secretaria_demandante})",
            ],
            [
                "R-02",
                "Planejamento",
                "Pesquisa de preços distorcida, desatualizada ou com sobrepreço/subpreço"
                + (" (atenção: há itens pendentes de cotação)" if tem_pendentes else ""),
                "Alta" if tem_pendentes else "Média",
                "Alto",
                "Licitação deserta/fracassada por preços inexequíveis ou prejuízo ao erário por sobrepreço.",
                "Consulta prioritária ao PNCP (Art. 23), saneamento estatístico de outliers (IN SEGES/ME nº 65/2021) e arquivamento dos PDFs comprobatórios.",
                "Refazer a cesta de preços com novas fontes oficiais e cotações formais antes da divulgação do edital.",
                f"{prof.agente_contratacao_nome} (Setor de Licitações)",
            ],
            [
                "R-03",
                "Planejamento",
                "Dimensionamento incorreto das quantidades estimadas ou insuficiência orçamentária",
                "Média",
                "Médio",
                "Desabastecimento durante a vigência ou impossibilidade de emissão de nota de empenho.",
                "Basear quantitativos em série histórica de consumo e obter certidão prévia de dotação orçamentária junto à Contabilidade.",
                "Suplementação orçamentária, remanejamento ou aditamento legal dentro dos limites do Art. 125 da Lei nº 14.133/2021.",
                "Setor de Contabilidade / Secretaria Demandante",
            ],
            # FASE 2 — SELEÇÃO DO FORNECEDOR
            [
                "R-04",
                "Seleção do Fornecedor",
                "Licitação deserta, fracassada ou baixa competitividade na sessão pública",
                "Média",
                "Alto",
                "Atraso na contratação e comprometimento da continuidade dos serviços públicos municipais.",
                "Divulgação ampla no PNCP (Art. 54), Diário Oficial e portal municipal; adoção do parcelamento por item e benefícios ME/EPP (LC nº 123/2006).",
                "Revisão dos preços estimados e exigências habilitatórias, republicação do certame ou avaliação de contratação direta (Art. 75, III).",
                f"{prof.agente_contratacao_nome} (Agente de Contratação)",
            ],
            [
                "R-05",
                "Seleção do Fornecedor",
                "Habilitação de licitante sem capacidade técnica, fiscal ou econômico-financeira",
                "Baixa",
                "Alto",
                "Inexecução contratual posterior, abandono da entrega ou sanções administrativas.",
                "Exigir estritamente a documentação dos Arts. 62 a 70 da Lei nº 14.133/2021 e consultar cadastros impeditivos (CEIS, CNEP, TCU e SICAF).",
                "Inabilitar o licitante desconforme, convocar o licitante subsequente na ordem de classificação (Art. 90, § 2º) e instaurar apuração.",
                f"{prof.agente_contratacao_nome} (Agente de Contratação)",
            ],
            [
                "R-06",
                "Seleção do Fornecedor",
                "Apresentação de proposta com preço manifestamente inexequível ou jogo de planilhas",
                "Média",
                "Médio",
                "Impossibilidade de cumprimento do contrato ou pedidos prematuros de reequilíbrio econômico.",
                "Definir critério objetivo de aceitabilidade de preços unitários e globais no Edital e realizar diligência de exequibilidade (Art. 59, § 2º).",
                "Desclassificar proposta inexequível após direito de demonstração e convocar próximo classificado.",
                f"{prof.agente_contratacao_nome} (Agente de Contratação)",
            ],
            # FASE 3 — GESTÃO CONTRATUAL
            [
                "R-07",
                "Gestão Contratual",
                "Atraso na entrega, entrega parcial ou fornecimento fora das especificações do TR",
                "Média",
                "Alto",
                "Prejuízo à população e paralisação das atividades da Secretaria Demandante.",
                "Estabelecer recebimento provisório e definitivo formal (Art. 140), cronograma claro e fiscalização ativa designada por portaria.",
                "Notificar formalmente a contratada para substituição imediata, reter pagamento da parcela irregular e aplicar multas (Arts. 155–156).",
                f"Fiscal do Contrato ({prof.secretaria_demandante})",
            ],
            [
                "R-08",
                "Gestão Contratual",
                "Atraso nos pagamentos à Contratada ou falhas no controle de saldo/vigência",
                "Baixa",
                "Médio",
                "Incidência de juros/correção monetária, desinteresse de fornecedores ou risco de suspensão contratual (Art. 137, § 2º, IV).",
                "Acompanhar cronograma físico-financeiro, atestar notas fiscais em até 5 dias úteis e manter controle de vigência com 90 dias de antecedência.",
                "Priorizar regularização financeira junto à Tesouraria e formalizar termo aditivo tempestivo antes do término da vigência.",
                "Gestor do Contrato / Secretaria de Finanças",
            ],
            [
                "R-09",
                "Gestão Contratual",
                "Desequilíbrio econômico-financeiro ou descumprimento de encargos trabalhistas/fiscais",
                "Baixa",
                "Médio",
                "Ruptura contratual ou risco de responsabilização subsidiária da Administração.",
                "Conferir certidões de regularidade fiscal e trabalhista (CND/FGTS/CNDT) a cada pagamento e fixar índice oficial de reajuste (IPCA).",
                "Analisar tecnicamente pedidos de reequilíbrio com lastro documental (Art. 124, II, 'd') ou promover extinção contratual motivada.",
                "Gestor do Contrato / Procuradoria Jurídica",
            ],
        ]

        builder.add_table(
            headers=[
                "ID",
                "Fase",
                "Risco Identificado",
                "Prob.",
                "Imp.",
                "Dano Potencial",
                "Ação Preventiva",
                "Ação de Contingência",
                "Responsável",
            ],
            rows=risk_rows,
            col_widths_ratio=[0.6, 1.3, 2.5, 0.8, 0.8, 2.3, 2.8, 2.7, 1.8],
            alignments=["center", "center", "left", "center", "center", "left", "left", "left", "left"],
            font_size_pt=8.2,
        )

        builder.end_landscape_section()

        builder.add_heading("3. Diretrizes de Monitoramento Contínuo")
        builder.add_paragraph(
            "Este Mapa de Gerenciamento de Riscos deverá ser atualizado pela Equipe de Planejamento, pelo "
            "Agente de Contratação e pelo Fiscal do Contrato sempre que ocorrer evento relevante ou alteração "
            "nas condições de execução, servindo de subsídio obrigatório ao Controle Interno (art. 169 da Lei nº 14.133/2021)."
        )

        builder.add_signature_block(
            [
                (prof.agente_contratacao_nome, f"{prof.agente_contratacao_cargo} — Elaboração"),
                (prof.secretario_nome, f"{prof.secretario_cargo} — Aprovação"),
            ]
        )

        out_path = self.output_path(state)
        builder.save(out_path)

        state.shared_context["mapa_riscos"] = {
            "total_riscos": len(risk_rows),
            "fases": ["Planejamento", "Seleção do Fornecedor", "Gestão Contratual"],
        }

        summary = (
            f"Mapa de Gerenciamento de Riscos (A4 Paisagem) gerado com {len(risk_rows)} riscos mapeados "
            "nas fases de Planejamento, Seleção do Fornecedor e Gestão Contratual."
        )
        log("success", f"Bot 5 concluído: {self.filename} gerado com sucesso.")
        return builder.preview_sections, summary, []
