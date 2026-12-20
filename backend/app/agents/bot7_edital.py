from __future__ import annotations

from typing import Callable

from app.agents.base import BaseSpecialistBot
from app.docx_builder import format_brl, format_qty
from app.models import ProcessState


class Bot7Edital(BaseSpecialistBot):
    bot_id = 7
    bot_key = "edital"
    title = "Edital de Licitação Completo"
    legal_basis = "Art. 25 da Lei nº 14.133/2021 e LC nº 123/2006"
    filename = "07_Edital_Licitacao.docx"

    async def run(
        self,
        state: ProcessState,
        log: Callable[[str, str], None],
    ) -> tuple[list[dict], str, list[str]]:
        log("info", "Acionando Bot 7 — Redigindo Edital Completo (Art. 25, Lei 14.133/2021 + LC 123/2006)...")
        builder = self.create_builder(state)
        prof = state.profile
        params = state.params
        objeto = state.objeto_consolidado
        pricing = state.pricing
        valor_global = pricing.valor_global_estimado if pricing else 0.0

        # Classificação ME/EPP automática conforme Art. 48 da LC nº 123/2006
        itens_exclusivos_me = []
        itens_ampla = []
        if pricing:
            for r in pricing.itens:
                if 0 < r.preco_total_estimado <= 80000.0:
                    itens_exclusivos_me.append(r.item)
                else:
                    itens_ampla.append(r.item)

        builder.add_document_title(
            title=f"Edital de {params.modalidade}",
            subtitle=f"PROCESSO ADMINISTRATIVO Nº {params.numero_processo} — EXERCÍCIO {params.exercicio_financeiro}",
            legal_basis=f"Regência Legal: Lei Federal nº 14.133/2021 ({self.legal_basis})",
        )

        # Preâmbulo Completo
        builder.add_heading("Preâmbulo")
        builder.add_paragraph(
            f"O MUNICÍPIO DE {prof.municipio_uf.upper()}, por intermédio da {prof.prefeitura_nome.upper()}, "
            f"inscrita no CNPJ sob o nº {prof.cnpj}, com sede à {prof.endereco}, mediante a {prof.secretaria_demandante} "
            f"e o(a) Agente de Contratação / Pregoeiro(a) {prof.agente_contratacao_nome} ({prof.agente_contratacao_cargo}), "
            f"torna público, para conhecimento dos interessados, que realizará licitação na modalidade "
            f"{params.modalidade.upper()}, na forma ELETRÔNICA, com critério de julgamento "
            f"{params.criterio_julgamento.upper()}, modo de disputa ABERTO, nos termos da Lei Federal nº 14.133, "
            f"de 1º de abril de 2021, da Lei Complementar nº 123/2006 (e suas alterações), e demais normas "
            f"regulamentares aplicáveis e exigências estabelecidas neste Edital e seus anexos."
        )

        builder.add_key_value_table(
            [
                ("Processo Administrativo", params.numero_processo),
                ("Modalidade / Forma", f"{params.modalidade} — Eletrônico" + (" (Sistema de Registro de Preços)" if params.usar_sistema_registro_precos else "")),
                ("Critério de Julgamento", params.criterio_julgamento),
                ("Modo de Disputa", "Aberto (Art. 56, I, da Lei nº 14.133/2021)"),
                ("Valor Global Máximo Estimado", format_brl(valor_global)),
                ("Divulgação Oficial", "Portal Nacional de Contratações Públicas (PNCP — Art. 54) e Portal Oficial do Município"),
                ("Prazo Mínimo de Divulgação", "Mínimo de 08 (oito) dias úteis para bens ou 10 (dez) dias úteis para serviços comuns (Art. 55)"),
                ("Tratamento ME/EPP (LC 123/2006)", f"Itens exclusivos (≤ R$ 80.000): {itens_exclusivos_me or 'A definir conforme valores finais'}"),
            ]
        )

        # 1. Do Objeto
        builder.add_heading("1. Do Objeto (Art. 25, caput)")
        builder.add_paragraph(
            f"1.1. O objeto da presente licitação é: {objeto}, conforme condições, quantidades, valores máximos "
            f"aceitáveis e exigências técnicas estabelecidas no Termo de Referência (Anexo I — Peça 06) e no "
            f"Estudo Técnico Preliminar (Anexo II — Peça 04), que integram este Edital independentemente de transcrição."
        )
        builder.add_paragraph(
            f"1.2. O valor total estimado para a contratação é de {format_brl(valor_global)}, apurado por meio "
            f"de pesquisa oficial de preços no PNCP (Peça 02), constituindo-se em limite máximo de aceitabilidade "
            f"das propostas (art. 59, inciso III, da Lei nº 14.133/2021)."
        )

        # Quadro Resumo de Coerência com o TR
        headers = ["Item", "Descrição", "Unid.", "Qtd.", "Valor Unit. Máx.", "Valor Total Máx.", "Participação LC 123/06"]
        rows: list[list[str]] = []
        if pricing:
            for r in pricing.itens:
                part = "Exclusivo ME/EPP" if (0 < r.preco_total_estimado <= 80000.0) else "Ampla / Cota 25% ME/EPP"
                rows.append(
                    [
                        str(r.item),
                        r.descricao,
                        r.unidade,
                        format_qty(r.quantidade),
                        format_brl(r.preco_unitario_referencia) if r.preco_unitario_referencia > 0 else "PENDENTE",
                        format_brl(r.preco_total_estimado) if r.preco_total_estimado > 0 else "PENDENTE",
                        part,
                    ]
                )
        rows.append(["", "VALOR GLOBAL MÁXIMO ACEITÁVEL", "", "", "TOTAL:", format_brl(valor_global), ""])
        builder.add_table(
            headers=headers,
            rows=rows,
            col_widths_ratio=[0.6, 3.8, 0.8, 0.9, 1.4, 1.5, 1.8],
            alignments=["center", "left", "center", "right", "right", "right", "center"],
            font_size_pt=8.5,
            highlight_last_row=True,
        )

        # 2. Condições de Participação e Tratamento ME/EPP
        builder.add_heading("2. Das Condições de Participação e Tratamento Diferenciado ME/EPP (LC nº 123/2006)")
        builder.add_bullet_list(
            [
                "2.1. Poderão participar deste certame os interessados cujo ramo de atividade seja compatível com o objeto desta licitação e que estejam previamente credenciados no sistema eletrônico indicado no aviso de licitação.",
                "2.2. Em estrito cumprimento aos arts. 42 a 49 da Lei Complementar nº 123/2006 e ao art. 4º da Lei nº 14.133/2021, será assegurada: (a) participação exclusiva de Microempresas (ME) e Empresas de Pequeno Porte (EPP) nos itens cujo valor total estimado seja de até R$ 80.000,00; (b) cota reservada de até 25% para bens divisíveis acima desse limite; (c) empate ficto de até 5% (Pregão) ou 10% (demais modalidades); e (d) prazo de 05 (cinco) dias úteis para regularização fiscal tardia.",
                "2.3. Não poderão disputar esta licitação aqueles enquadrados nas vedações do art. 14 da Lei nº 14.133/2021, bem como empresas punidas com impedimento de licitar/contratar (art. 156, III) ou declaração de inidoneidade (art. 156, IV), aferidos nos cadastros CEIS e CNEP.",
            ]
        )

        # 3. Apresentação de Propostas e Fase de Lances
        builder.add_heading("3. Da Apresentação das Propostas e da Formulação de Lances (Arts. 56 e 57)")
        builder.add_bullet_list(
            [
                "3.1. Os licitantes encaminharão exclusivamente por meio do sistema eletrônico sua proposta inicial com a descrição do objeto ofertado, marca/modelo (quando aplicável) e preço unitário e total, até a data e o horário estabelecidos para abertura da sessão pública.",
                "3.2. No modo de disputa ABERTO, a etapa de envio de lances durará 10 (dez) minutos e será prorrogada automaticamente pelo sistema quando houver lance ofertado nos últimos 02 (dois) minutos do período de duração da sessão pública.",
                "3.3. O intervalo mínimo de diferença de valores entre os lances será de 0,5% (meio por cento) ou R$ 0,01, incidindo tanto em relação aos lances intermediários quanto em relação à proposta que cobrir a melhor oferta.",
                "3.4. O prazo de validade da proposta não será inferior a 60 (sessenta) dias corridos, contados da data de sua apresentação.",
            ]
        )

        # 4. Julgamento das Propostas (Arts. 59 a 61)
        builder.add_heading("4. Do Julgamento das Propostas e Negociação (Arts. 59 a 61)")
        builder.add_paragraph(
            f"4.1. Encerrada a etapa de lances, o Agente de Contratação verificará a conformidade da proposta "
            f"classificada em primeiro lugar sob o critério de {params.criterio_julgamento}, desclassificando "
            f"aquelas que contiverem vícios insanáveis, não obedecerem às especificações técnicas do Termo de "
            f"Referência, apresentarem preços inexequíveis ou permanecerem acima do orçamento estimado (art. 59)."
        )
        builder.add_paragraph(
            "4.2. Definido o resultado do julgamento, a Administração poderá negociar condições mais vantajosas "
            "com o primeiro colocado (art. 61), acompanhada pelos demais licitantes em sessão pública transparente."
        )

        # 5. Habilitação (Arts. 62 a 70)
        builder.add_heading("5. Da Fase de Habilitação (Arts. 62 a 70)")
        builder.add_paragraph(
            "5.1. Os documentos de habilitação jurídica, fiscal, social, trabalhista, econômico-financeira e "
            "técnica exigidos no item 7 do Termo de Referência (Peça 06) serão exigidos somente do licitante "
            "vencedor (art. 63, II), que disporá do prazo de até 02 (duas) horas após convocação no sistema "
            "para envio da proposta readequada e documentos complementares."
        )

        # 6. Impugnações, Esclarecimentos e Recursos (Arts. 164 e 165)
        builder.add_heading("6. Dos Pedidos de Esclarecimento, Impugnações e Recursos (Arts. 164 e 165)")
        builder.add_bullet_list(
            [
                "6.1. Impugnações e Esclarecimentos (Art. 164): Qualquer pessoa é parte legítima para impugnar este Edital por irregularidade na aplicação da Lei nº 14.133/2021 ou solicitar esclarecimentos, devendo protocolar o pedido em até 03 (três) dias úteis antes da data de abertura do certame. A resposta será divulgada em sítio eletrônico oficial no prazo de até 03 (três) dias úteis, limitado ao último dia útil anterior à abertura.",
                "6.2. Recursos Administrativos (Art. 165): A intenção de recorrer deverá ser manifestada imediatamente após a declaração do vencedor, sob pena de preclusão. O prazo para apresentação das razões recursais será de 03 (três) dias úteis, ficando os demais licitantes intimados para contrarrazões em igual prazo.",
            ]
        )

        # 7. Infrações e Sanções Administrativas (Arts. 155 e 156)
        builder.add_heading("7. Das Infrações e Sanções Administrativas (Arts. 155 e 156)")
        builder.add_paragraph(
            "7.1. Comete infração administrativa, nos termos do art. 155 da Lei nº 14.133/2021, o licitante ou "
            "contratado que deixar de entregar documentação exigida, não mantiver a proposta, fraudar a "
            "licitação, comportar-se de modo inidôneo ou dar causa à inexecução total ou parcial do contrato."
        )
        builder.add_bullet_list(
            [
                "Advertência (art. 156, I), exclusivamente por inexecução parcial quando não se justificar penalidade mais grave;",
                "Multa moratória de 0,5% (cinco décimos por cento) por dia de atraso injustificado e multa compensatória de 10% (dez por cento) a 30% (trinta por cento) sobre o valor do contrato (art. 156, II e § 3º);",
                "Impedimento de licitar e contratar no âmbito da Administração Pública Municipal pelo prazo máximo de 03 (três) anos (art. 156, III e § 4º);",
                "Declaração de inidoneidade para licitar ou contratar no âmbito da Administração Pública direta e indireta de todos os entes federativos, pelo prazo mínimo de 03 (três) e máximo de 06 (seis) anos (art. 156, IV e § 5º).",
            ]
        )

        # 8. Adjudicação, Homologação e Disposições Finais
        builder.add_heading("8. Da Adjudicação, Homologação e Disposições Finais")
        builder.add_paragraph(
            f"8.1. Encerradas as fases de julgamento e habilitação, e exauridos os recursos administrativos, o "
            f"processo será encaminhado à Autoridade Superior ({prof.prefeito_nome} — {prof.prefeito_cargo}) "
            f"para adjudicação do objeto e homologação da licitação (art. 71, IV, da Lei nº 14.133/2021)."
        )
        builder.add_paragraph(
            "8.2. Integram este Edital, para todos os fins e efeitos, os seguintes anexos: "
            "Anexo I — Termo de Referência (Peça 06); Anexo II — Estudo Técnico Preliminar (Peça 04); "
            "Anexo III — Mapa Comparativo de Preços (Peça 02); Anexo IV — Minuta do Contrato Administrativo (Peça 08)."
        )
        builder.add_paragraph(
            f"8.3. Fica eleito o Foro da Comarca de {prof.municipio_uf} para dirimir quaisquer questões "
            f"oriundas deste Edital que não possam ser resolvidas administrativamente."
        )

        builder.add_signature_block(
            [
                (prof.agente_contratacao_nome, prof.agente_contratacao_cargo),
                (prof.prefeito_nome, f"{prof.prefeito_cargo} — Autoridade Competente"),
            ]
        )

        out_path = self.output_path(state)
        builder.save(out_path)

        state.shared_context["edital"] = {
            "modalidade": params.modalidade,
            "criterio_julgamento": params.criterio_julgamento,
            "itens_exclusivos_me": itens_exclusivos_me,
            "valor_global_estimado": valor_global,
        }

        summary = (
            f"Edital de {params.modalidade} elaborado com preâmbulo completo, tratamento ME/EPP (LC 123/2006), "
            f"regras de disputa, habilitação, recursos (Art. 165) e sanções (Arts. 155–156), 100% coerente com TR e ETP."
        )
        log("success", f"Bot 7 concluído: {self.filename} gerado com sucesso.")
        return builder.preview_sections, summary, []
