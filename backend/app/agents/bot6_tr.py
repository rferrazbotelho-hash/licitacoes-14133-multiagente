from __future__ import annotations

from typing import Callable

from app.agents.base import BaseSpecialistBot
from app.docx_builder import format_brl, format_qty
from app.models import ProcessState


class Bot6TermoReferencia(BaseSpecialistBot):
    bot_id = 6
    bot_key = "termo_referencia"
    title = "Termo de Referência (TR)"
    legal_basis = "Art. 6º, XXIII e Art. 40 da Lei nº 14.133/2021"
    filename = "06_Termo_de_Referencia.docx"

    async def run(
        self,
        state: ProcessState,
        log: Callable[[str, str], None],
    ) -> tuple[list[dict], str, list[str]]:
        log("info", "Acionando Bot 6 — Elaborando Termo de Referência completo (Art. 6º, XXIII e Art. 40)...")
        builder = self.create_builder(state)
        prof = state.profile
        params = state.params
        objeto = state.objeto_consolidado
        pricing = state.pricing
        valor_global = pricing.valor_global_estimado if pricing else 0.0

        builder.add_document_title(
            title="Termo de Referência — TR",
            subtitle=f"Processo Administrativo nº {params.numero_processo} — {params.modalidade}",
            legal_basis=f"Fundamentação Legal: {self.legal_basis}",
        )

        # 1. Definição do Objeto (Art. 6º, XXIII, "a")
        builder.add_heading("1. Definição do Objeto e Tabela Consolidada de Itens (Art. 6º, XXIII, 'a')")
        builder.add_paragraph(
            f"O presente Termo de Referência tem por objeto: {objeto}, nos termos, especificações técnicas, "
            f"quantitativos e valores referenciais consolidados na pesquisa oficial de preços (Peça 02), "
            f"conforme discriminado na tabela abaixo:"
        )

        headers = ["Item", "Especificação Técnica do Objeto", "Unid.", "Qtd.", "Valor Unit. Máximo", "Valor Total Estimado"]
        rows: list[list[str]] = []
        if pricing:
            for r in pricing.itens:
                desc_txt = r.descricao
                if r.codigo_catalogo:
                    desc_txt += f" (CATMAT/CATSER: {r.codigo_catalogo})"
                rows.append(
                    [
                        str(r.item),
                        desc_txt,
                        r.unidade,
                        format_qty(r.quantidade),
                        format_brl(r.preco_unitario_referencia) if r.preco_unitario_referencia > 0 else "PENDENTE",
                        format_brl(r.preco_total_estimado) if r.preco_total_estimado > 0 else "PENDENTE",
                    ]
                )
        else:
            for it in state.items:
                rows.append([str(it.item), it.descricao, it.unidade, format_qty(it.quantidade), "PENDENTE", "PENDENTE"])
        rows.append(["", "VALOR GLOBAL MÁXIMO ESTIMADO DA CONTRATAÇÃO", "", "", "TOTAL:", format_brl(valor_global)])

        builder.add_table(
            headers=headers,
            rows=rows,
            col_widths_ratio=[0.7, 4.5, 1.0, 1.0, 1.6, 1.8],
            alignments=["center", "left", "center", "right", "right", "right"],
            highlight_last_row=True,
        )

        builder.add_paragraph(
            f"Natureza do Objeto: Os bens/serviços objeto desta contratação são caracterizados como comuns "
            f"(art. 6º, XIII, da Lei nº 14.133/2021), cujos padrões de desempenho e qualidade podem ser "
            f"objetivamente definidos pelo edital por meio de especificações usuais de mercado. "
            f"Prazo de vigência da contratação: {params.vigencia_meses} meses contados da assinatura do contrato, "
            f"na forma do art. 105 da Lei nº 14.133/2021."
        )

        # 2. Fundamentação da Contratação (Art. 6º, XXIII, "b")
        builder.add_heading("2. Fundamentação e Descrição da Necessidade da Contratação (Art. 6º, XXIII, 'b')")
        builder.add_paragraph(
            f"A fundamentação detalhada da contratação e de seus quantitativos encontra-se pormenorizada no "
            f"Documento de Formalização da Demanda (Peça 01) e no Estudo Técnico Preliminar (Peça 04), "
            f"apêndice deste Termo de Referência. O objeto está previsto no Plano de Contratações Anual (PCA) "
            f"do exercício de {params.exercicio_financeiro} da {prof.prefeitura_nome}."
        )

        # 3. Descrição da Solução e Requisitos Técnicos (Art. 6º, XXIII, "c" e "d")
        builder.add_heading("3. Descrição da Solução e Requisitos da Contratação (Art. 6º, XXIII, 'c' e 'd')")
        builder.add_bullet_list(
            [
                "Todos os produtos/materiais deverão ser novos, de primeiro uso, acondicionados em embalagens originais e íntegras, acompanhados de manual/certificado de garantia quando aplicável.",
                "Sustentabilidade: observar critérios de sustentabilidade ambiental previstos no Guia Nacional de Contratações Sustentáveis e na Política Nacional de Resíduos Sólidos (Lei nº 12.305/2010).",
                "Subcontratação: não será admitida a subcontratação do objeto contratual, salvo autorização expressa e motivada para parcelas acessórias de frete/logística.",
                "Garantia da Contratação: dispensada ou exigida conforme definição na Minuta Contratual (Art. 96 da Lei nº 14.133/2021), mantida a garantia legal integral sobre os bens/serviços entregues.",
            ]
        )

        # 4. Modelo de Execução do Objeto (Art. 6º, XXIII, "e")
        builder.add_heading("4. Modelo de Execução do Objeto — Prazos, Locais e Recebimento (Art. 6º, XXIII, 'e')")
        builder.add_bullet_list(
            [
                f"Prazo de Entrega / Execução: até {params.prazo_entrega_dias} (quinze ou conforme definido) dias úteis a contar do recebimento da Ordem de Fornecimento / Nota de Empenho.",
                f"Local de Entrega: Sede da {prof.secretaria_demandante} / Almoxarifado Central da {prof.prefeitura_nome}, situado à {prof.endereco}, em horário comercial (08h às 17h), sem custo adicional de frete ou descarregamento.",
                "Recebimento Provisório (Art. 140, II, 'a'): no ato da entrega, pelo responsável pelo acompanhamento e fiscalização do contrato, mediante termo detalhado/recibo, para efeito de posterior verificação de conformidade.",
                "Recebimento Definitivo (Art. 140, II, 'b'): no prazo máximo de 05 (cinco) dias úteis após o recebimento provisório, mediante verificação da qualidade, quantidade e integral aderência às especificações técnicas.",
                "Recusa e Substituição: os bens/serviços rejeitados no todo ou em parte deverão ser substituídos ou corrigidos pela Contratada no prazo máximo de 05 (cinco) dias úteis, às suas expensas, sem prejuízo da aplicação de penalidades.",
            ]
        )

        # 5. Modelo de Gestão e Fiscalização do Contrato (Art. 6º, XXIII, "f")
        builder.add_heading("5. Modelo de Gestão e Fiscalização do Contrato (Art. 6º, XXIII, 'f' e Art. 117)")
        builder.add_paragraph(
            "O contrato deverá ser executado fielmente pelas partes, de acordo com as cláusulas avençadas "
            "e as normas da Lei nº 14.133/2021, respondendo cada parte pelas consequências de sua inexecução "
            "total ou parcial. A execução será acompanhada e fiscalizada por Fiscal de Contrato formalmente "
            "designado pela Secretaria Demandante (art. 117), ao qual competirá anotar em registro próprio "
            "todas as ocorrências relacionadas à execução, determinando o que for necessário à regularização "
            "das faltas ou defeitos observados."
        )

        # 6. Critérios de Medição e Pagamento (Art. 6º, XXIII, "g")
        builder.add_heading("6. Critérios de Medição e de Pagamento (Art. 6º, XXIII, 'g' e Art. 141)")
        builder.add_bullet_list(
            [
                "Liquidação: recebida a Nota Fiscal/Fatura após o recebimento definitivo, correrá o prazo de até 10 (dez) dias úteis para liquidação da despesa, condicionada à conferência da regularidade fiscal e trabalhista.",
                "Prazo de Pagamento: o pagamento será efetuado no prazo máximo de até 30 (trinta) dias corridos contados da finalização da liquidação da despesa, exclusivamente mediante transferência bancária (PIX/TED) para conta de titularidade da Contratada.",
                "Ordem Cronológica: os pagamentos observarão rigorosamente a ordem cronológica para cada fonte diferenciada de recursos (art. 141 da Lei nº 14.133/2021).",
                "Retenções Tributárias: quando do pagamento, serão efetuadas as retenções tributárias previstas na legislação aplicável (ISSQN, IRRF — IN RFB nº 1.234/2012 e INSS, se couber).",
            ]
        )

        # 7. Forma e Critérios de Seleção do Fornecedor e Habilitação (Art. 6º, XXIII, "h")
        builder.add_heading("7. Forma, Critérios de Seleção do Fornecedor e Exigências de Habilitação (Arts. 62 a 70)")
        builder.add_paragraph(
            f"O fornecedor será selecionado mediante procedimento de {params.modalidade}, sob a forma "
            f"eletrônica, com adoção do critério de julgamento {params.criterio_julgamento}. Para fins "
            f"de habilitação, o licitante vencedor deverá comprovar os seguintes requisitos:"
        )
        builder.add_bullet_list(
            [
                "Habilitação Jurídica (Art. 66): ato constitutivo, estatuto ou contrato social consolidado e em vigor, devidamente registrado na Junta Comercial, acompanhado de documento de identificação do representante legal.",
                "Habilitação Fiscal, Social e Trabalhista (Art. 68): inscrição no CNPJ; inscrição estadual/municipal; Certidão Negativa de Débitos Federais e Dívida Ativa da União (RFB/PGFN); Certidões Negativas Estadual e Municipal; Certificado de Regularidade do FGTS (CRF); Certidão Negativa de Débitos Trabalhistas (CNDT); e declaração de cumprimento do art. 7º, XXXIII, da Constituição Federal.",
                "Habilitação Econômico-Financeira (Art. 69): Certidão Negativa de Falência ou Recuperação Judicial expedida pelo distribuidor da sede do licitante (emitida há menos de 90 dias) e balanço patrimonial/demonstrações contábeis dos 2 (dois) últimos exercícios sociais, quando exigível pelo vulto da contratação.",
                "Qualificação Técnica (Art. 67): apresentação de, no mínimo, 01 (um) Atestado de Capacidade Técnica fornecido por pessoa jurídica de direito público ou privado, comprovando fornecimento/execução pertinente e compatível em características com o objeto licitado.",
            ]
        )

        # 8. Estimativa do Valor e Adequação Orçamentária (Art. 6º, XXIII, "i" e "j")
        builder.add_heading("8. Estimativa do Valor e Adequação Orçamentária (Art. 6º, XXIII, 'i' e 'j')")
        builder.add_key_value_table(
            [
                ("Valor Global Estimado", format_brl(valor_global)),
                ("Fonte da Pesquisa de Preços", "Mapa Comparativo de Preços Saneado — PNCP / IN SEGES/ME nº 65/2021 (Peça 02)"),
                ("Exercício Financeiro", str(params.exercicio_financeiro)),
                ("Dotação Orçamentária", params.dotacao_orcamentaria),
            ]
        )

        builder.add_signature_block(
            [
                (prof.secretario_nome, f"{prof.secretario_cargo} — Aprovação do Termo de Referência"),
                (prof.agente_contratacao_nome, f"{prof.agente_contratacao_cargo} — Elaboração Técnica"),
            ]
        )

        out_path = self.output_path(state)
        builder.save(out_path)

        state.shared_context["termo_referencia"] = {
            "valor_global_estimado": valor_global,
            "prazo_entrega_dias": params.prazo_entrega_dias,
            "vigencia_meses": params.vigencia_meses,
            "recebimento_definitivo_dias": 5,
            "prazo_pagamento_dias": 30,
        }

        summary = (
            f"Termo de Referência completo (Art. 6º, XXIII e Art. 40) com {len(state.items)} item(ns), "
            f"valor máximo de {format_brl(valor_global)}, execução, fiscalização, pagamento e habilitação."
        )
        log("success", f"Bot 6 concluído: {self.filename} gerado com sucesso.")
        return builder.preview_sections, summary, []
