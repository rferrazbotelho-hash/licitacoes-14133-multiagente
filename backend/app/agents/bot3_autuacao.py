from __future__ import annotations

from datetime import datetime
from typing import Callable

from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.agents.base import BaseSpecialistBot
from app.docx_builder import format_brl, format_date_extenso
from app.models import ProcessState


class Bot3Autuacao(BaseSpecialistBot):
    bot_id = 3
    bot_key = "autuacao"
    title = "Autuação do Processo Administrativo e Despachos"
    legal_basis = "Art. 12, VI e Art. 18 da Lei nº 14.133/2021"
    filename = "03_Autuacao_Processo_Administrativo.docx"

    async def run(
        self,
        state: ProcessState,
        log: Callable[[str, str], None],
    ) -> tuple[list[dict], str, list[str]]:
        log("info", "Acionando Bot 3 — Gerando Capa de Autuação, Termo de Abertura, Despachos e Checklist...")
        builder = self.create_builder(state)
        prof = state.profile
        params = state.params
        objeto = state.objeto_consolidado
        valor_global = state.pricing.valor_global_estimado if state.pricing else 0.0
        tem_pendentes = bool(state.pricing and state.pricing.itens_pendentes > 0)

        # ======================================================================
        # PARTE 1 — CAPA DE AUTUAÇÃO DO PROCESSO LICITATÓRIO
        # ======================================================================
        builder.add_document_title(
            title="Capa de Autuação — Processo Administrativo Licitatório",
            subtitle=f"PROCESSO ADMINISTRATIVO Nº {params.numero_processo}",
            legal_basis=f"Regência Legal: Lei Federal nº 14.133/2021 — Exercício {params.exercicio_financeiro}",
        )

        builder.add_callout_box(
            title="IDENTIFICAÇÃO OFICIAL DOS AUTOS",
            text=(
                f"{prof.prefeitura_nome.upper()} • {prof.secretaria_demandante.upper()} • "
                f"MODALIDADE: {params.modalidade.upper()} • CRITÉRIO: {params.criterio_julgamento.upper()}"
            ),
        )

        builder.add_key_value_table(
            [
                ("Número do Processo Administrativo", params.numero_processo),
                ("Data de Autuação", datetime.now().strftime("%d/%m/%Y")),
                ("Exercício Financeiro", str(params.exercicio_financeiro)),
                ("Órgão / Entidade Promotora", f"{prof.prefeitura_nome} (CNPJ: {prof.cnpj})"),
                ("Unidade Requisitante", prof.secretaria_demandante),
                ("Modalidade de Licitação", params.modalidade + (" (SRP)" if params.usar_sistema_registro_precos else "")),
                ("Critério de Julgamento", params.criterio_julgamento),
                ("Objeto Resumido", objeto),
                ("Quantidade de Itens", f"{len(state.items)} item(ns)"),
                (
                    "Valor Global Estimado",
                    format_brl(valor_global) + (" (parcial — pendência de cotação)" if tem_pendentes else ""),
                ),
                ("Agente de Contratação Responsável", f"{prof.agente_contratacao_nome} — {prof.agente_contratacao_cargo}"),
                ("Autoridade Competente", f"{prof.prefeito_nome} — {prof.prefeito_cargo}"),
            ]
        )

        builder.add_paragraph(
            "PROCESSO DEVIDAMENTE AUTUADO, PROTOCOLADO E NUMERADO SEQUENCIALMENTE, EM CONFORMIDADE COM "
            "O ART. 12, INCISO VI, DA LEI FEDERAL Nº 14.133/2021 (ATUAÇÃO PREFERENCIALMENTE EM FORMATO DIGITAL).",
            align=WD_ALIGN_PARAGRAPH.CENTER,
            italic=True,
        )

        # ======================================================================
        # PARTE 2 — TERMO DE ABERTURA E AUTUAÇÃO
        # ======================================================================
        builder.add_page_break()
        builder.add_document_title(
            title="Termo de Abertura e Autuação de Processo Administrativo",
            subtitle=f"Processo Administrativo nº {params.numero_processo}",
            legal_basis="Art. 12, VI e Art. 18 da Lei nº 14.133/2021",
        )

        builder.add_paragraph(
            f"Aos {format_date_extenso()}, na sede da {prof.prefeitura_nome}, situada à {prof.endereco}, "
            f"em cumprimento à determinação da Autoridade Competente e à formalização da demanda apresentada "
            f"pela {prof.secretaria_demandante}, PROCEDO À ABERTURA E AUTUAÇÃO do presente Processo "
            f"Administrativo sob o nº {params.numero_processo}, tendo por objeto: {objeto}."
        )
        builder.add_paragraph(
            f"Os autos inauguram-se com o Documento de Formalização da Demanda (DFD — Peça 01) e o "
            f"Relatório Técnico de Pesquisa de Preços e Mapa Comparativo no PNCP (Peça 02), devendo receber "
            f"numeração sequencial crescente de folhas/documentos em todas as peças subsequentes da fase "
            f"preparatória (ETP, Mapa de Riscos, Termo de Referência, Edital, Minuta Contratual, Pareceres "
            f"Contábil, de Controle Interno e Jurídico)."
        )

        builder.add_signature_block(
            [
                (prof.agente_contratacao_nome, f"{prof.agente_contratacao_cargo} — Setor de Licitações"),
            ]
        )

        # ======================================================================
        # PARTE 3 — DESPACHOS DE ENCAMINHAMENTO PARA OS SETORES INTERESSADOS
        # ======================================================================
        builder.add_page_break()
        builder.add_document_title(
            title="Despacho Conjunto de Encaminhamento Setorial",
            subtitle=f"Processo Administrativo nº {params.numero_processo}",
            legal_basis="Fluxo de Tramitação Interna da Fase Preparatória — Lei nº 14.133/2021",
        )

        builder.add_paragraph(
            "Determino a tramitação sequencial dos presentes autos aos setores abaixo discriminados, "
            "para manifestação formal, certificação e emissão dos respectivos atos de competência:"
        )

        despachos = [
            [
                "1º — Secretaria Demandante",
                f"{prof.secretaria_demandante}\n({prof.secretario_nome})",
                "Validar a especificação final dos itens, aprovar o Estudo Técnico Preliminar (ETP), "
                "o Mapa de Gerenciamento de Riscos e o Termo de Referência (TR), atestando o alinhamento ao PCA.",
            ],
            [
                "2º — Setor de Contabilidade / Finanças",
                "Departamento de Contabilidade e Orçamento",
                f"Certificar a existência de saldo orçamentário e indicar a classificação funcional-programática "
                f"e dotação específica para o valor estimado de {format_brl(valor_global)}, nos termos do art. 18 e art. 150 da Lei nº 14.133/2021.",
            ],
            [
                "3º — Controladoria / Controle Interno",
                "Unidade Central de Controle Interno",
                "Auditar a conformidade da pesquisa de preços (Art. 23 e IN SEGES/ME nº 65/2021), "
                "a regularidade da autuação, a matriz de riscos e a coerência dos artefatos preparatórios (Art. 169).",
            ],
            [
                "4º — Procuradoria Jurídica Municipal",
                "Assessoria / Procuradoria Jurídica",
                "Realizar o controle prévio de legalidade mediante emissão de Parecer Jurídico conclusivo "
                "sobre a minuta do Edital, Termo de Referência e Minuta Contratual (Art. 53 da Lei nº 14.133/2021).",
            ],
            [
                "5º — Setor de Licitações e Contratos",
                f"Agente de Contratação\n({prof.agente_contratacao_nome})",
                "Após aprovação jurídica e autorização do Chefe do Executivo, publicar o Edital no PNCP "
                "(Art. 54), no Diário Oficial e conduzir a sessão pública eletrônica.",
            ],
        ]
        builder.add_table(
            headers=["Ordem / Setor Destinatário", "Responsável / Unidade", "Providência Solicitada"],
            rows=despachos,
            col_widths_ratio=[2.4, 2.6, 5.0],
            alignments=["left", "left", "left"],
        )

        # ======================================================================
        # PARTE 4 — CHECKLIST DE CONFORMIDADE PROCESSUAL (LEI 14.133/2021)
        # ======================================================================
        builder.add_heading("Checklist de Conformidade Processual — Fase Preparatória")
        checklist_rows = [
            ["01", "Documento de Formalização da Demanda (DFD)", "Art. 12, VII / Art. 72, I", "[ X ] Juntado (Peça 01)"],
            [
                "02",
                "Pesquisa de Preços no PNCP + Saneamento + Comprovantes",
                "Art. 23 / IN 65/2021",
                "[ ! ] Parcial — pendente cotação" if tem_pendentes else "[ X ] Juntado (Peça 02)",
            ],
            ["03", "Capa, Termo de Autuação e Despachos Setoriais", "Art. 12, VI", "[ X ] Juntado (Peça 03)"],
            ["04", "Estudo Técnico Preliminar (ETP)", "Art. 18, § 1º", "[   ] Em elaboração (Peça 04)"],
            ["05", "Mapa de Gerenciamento de Riscos", "Art. 18, X", "[   ] Em elaboração (Peça 05)"],
            ["06", "Termo de Referência (TR)", "Art. 6º, XXIII / Art. 40", "[   ] Em elaboração (Peça 06)"],
            ["07", "Reserva / Certidão de Dotação Orçamentária", "Art. 18 / Art. 150", "[   ] Aguardar Contabilidade"],
            ["08", "Minuta do Edital de Licitação", "Art. 25", "[   ] Em elaboração (Peça 07)"],
            ["09", "Minuta do Contrato Administrativo", "Arts. 89 a 95", "[   ] Em elaboração (Peça 08)"],
            ["10", "Manifestação do Controle Interno", "Art. 169", "[   ] Aguardar Controle Interno"],
            ["11", "Parecer Jurídico (Controle Prévio de Legalidade)", "Art. 53", "[   ] Aguardar Procuradoria"],
            ["12", "Autorização de Abertura e Publicação no PNCP", "Art. 54", "[   ] Aguardar Prefeito"],
        ]
        builder.add_table(
            headers=["Seq.", "Peça / Ato Processual", "Base Legal", "Situação nos Autos"],
            rows=checklist_rows,
            col_widths_ratio=[0.8, 4.4, 2.3, 2.5],
            alignments=["center", "left", "center", "center"],
        )

        builder.add_signature_block(
            [
                (prof.prefeito_nome, f"{prof.prefeito_cargo} — Autorização de Autuação"),
                (prof.agente_contratacao_nome, prof.agente_contratacao_cargo),
            ]
        )

        out_path = self.output_path(state)
        builder.save(out_path)

        state.shared_context["autuacao"] = {
            "numero_processo": params.numero_processo,
            "data_autuacao": datetime.now().strftime("%d/%m/%Y"),
            "setores_tramitacao": [
                "Secretaria Demandante",
                "Contabilidade/Dotação Orçamentária",
                "Controle Interno",
                "Procuradoria Jurídica",
                "Setor de Licitações",
            ],
        }

        summary = (
            f"Processo nº {params.numero_processo} autuado com Capa Formal, Termo de Abertura, "
            "Despachos para 5 setores interessados e Checklist de Conformidade da Lei nº 14.133/2021."
        )
        log("success", f"Bot 3 concluído: {self.filename} gerado com sucesso.")
        return builder.preview_sections, summary, []
