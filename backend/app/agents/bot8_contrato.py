from __future__ import annotations

from typing import Callable

from app.agents.base import BaseSpecialistBot
from app.docx_builder import format_brl, format_qty
from app.models import ProcessState


class Bot8MinutaContrato(BaseSpecialistBot):
    bot_id = 8
    bot_key = "minuta_contrato"
    title = "Minuta do Contrato Administrativo"
    legal_basis = "Arts. 89 a 95 (Cláusulas Obrigatórias do Art. 92) da Lei nº 14.133/2021"
    filename = "08_Minuta_Contrato.docx"

    async def run(
        self,
        state: ProcessState,
        log: Callable[[str, str], None],
    ) -> tuple[list[dict], str, list[str]]:
        log("info", "Acionando Bot 8 — Redigindo Minuta do Contrato Administrativo (Arts. 89 a 95 / Art. 92)...")
        builder = self.create_builder(state)
        prof = state.profile
        params = state.params
        objeto = state.objeto_consolidado
        pricing = state.pricing
        valor_global = pricing.valor_global_estimado if pricing else 0.0

        builder.add_document_title(
            title="Minuta do Contrato Administrativo Nº ____/" + str(params.exercicio_financeiro),
            subtitle=f"Processo Administrativo nº {params.numero_processo} — {params.modalidade}",
            legal_basis=f"Fundamentação Legal: {self.legal_basis}",
        )

        # Qualificação das Partes
        builder.add_paragraph(
            f"CONTRATO ADMINISTRATIVO QUE FAZEM ENTRE SI O MUNICÍPIO DE {prof.municipio_uf.upper()}, "
            f"POR INTERMÉDIO DA {prof.prefeitura_nome.upper()}, E A EMPRESA [RAZÃO SOCIAL DA CONTRATADA]."
        )
        builder.add_paragraph(
            f"CONTRATANTE: {prof.prefeitura_nome.upper()}, pessoa jurídica de direito público interno, "
            f"inscrita no CNPJ sob o nº {prof.cnpj}, com sede administrativa à {prof.endereco}, neste ato "
            f"representada pelo(a) Excelentíssimo(a) Sr.(a) Prefeito(a) Municipal {prof.prefeito_nome}, "
            f"assistido(a) pelo(a) {prof.secretario_cargo}, {prof.secretario_nome}, doravante denominada "
            f"simplesmente CONTRATANTE."
        )
        builder.add_paragraph(
            "CONTRATADA: [RAZÃO SOCIAL DA EMPRESA VENCEDORA], pessoa jurídica de direito privado, inscrita "
            "no CNPJ sob o nº [00.000.000/0001-00], sediada à [Endereço Completo], neste ato representada por "
            "seu representante legal [Nome Completo, Cargo, CPF], conforme atos constitutivos da empresa "
            "apresentados nos autos, doravante designada CONTRATADA."
        )
        builder.add_paragraph(
            f"Tendo em vista o que consta no Processo Administrativo nº {params.numero_processo} e em "
            f"observância às disposições da Lei Federal nº 14.133, de 1º de abril de 2021, resolvem celebrar "
            f"o presente Termo de Contrato, decorrente do(a) {params.modalidade}, mediante as cláusulas e "
            f"condições a seguir enunciadas (Art. 92 da Lei nº 14.133/2021):"
        )

        # Cláusula 1 — Objeto e Vinculação
        builder.add_heading("Cláusula Primeira — Do Objeto e da Vinculação (Art. 92, I e II)")
        builder.add_paragraph(
            f"1.1. O objeto do presente instrumento é a contratação de {objeto}, nas condições estabelecidas "
            f"no Termo de Referência (Peça 06) e no Edital (Peça 07), conforme planilha discriminativa abaixo:"
        )

        headers = ["Item", "Descrição", "Unid.", "Qtd.", "Valor Unitário (Ref./Prop.)", "Valor Total"]
        rows: list[list[str]] = []
        if pricing:
            for r in pricing.itens:
                rows.append(
                    [
                        str(r.item),
                        r.descricao,
                        r.unidade,
                        format_qty(r.quantidade),
                        format_brl(r.preco_unitario_referencia) if r.preco_unitario_referencia > 0 else "A definir na adjudicação",
                        format_brl(r.preco_total_estimado) if r.preco_total_estimado > 0 else "A definir na adjudicação",
                    ]
                )
        rows.append(["", "VALOR GLOBAL DO CONTRATO (REFERÊNCIA MÁXIMA)", "", "", "TOTAL:", format_brl(valor_global)])
        builder.add_table(
            headers=headers,
            rows=rows,
            col_widths_ratio=[0.7, 4.4, 0.9, 1.0, 1.7, 1.7],
            alignments=["center", "left", "center", "right", "right", "right"],
            highlight_last_row=True,
        )
        builder.add_paragraph(
            "1.2. Vinculam esta contratação, independentemente de transcrição: (a) o Termo de Referência; "
            "(b) o Edital da Licitação; (c) a Proposta do Contratado vencedora do certame; e (d) eventuais "
            "anexos dos documentos supracitados."
        )

        # Cláusula 2 — Vigência e Prorrogação
        builder.add_heading("Cláusula Segunda — Da Vigência e Prorrogação (Arts. 105 a 107)")
        builder.add_paragraph(
            f"2.1. O prazo de vigência da contratação é de {params.vigencia_meses} (doze ou conforme parâmetro) "
            f"meses, contados da data de sua assinatura, na forma do art. 105 da Lei nº 14.133/2021, "
            f"podendo ser prorrogado mediante termo aditivo devidamente justificado nos termos dos arts. 106 e 107 "
            f"da mesma Lei, quando caracterizado fornecimento ou serviço contínuo, atestada a vantajosidade."
        )

        # Cláusula 3 — Execução e Gestão Contratual
        builder.add_heading("Cláusula Terceira — Dos Modelos de Execução e Gestão Contratuais (Art. 92, IV e XVIII)")
        builder.add_paragraph(
            f"3.1. O regime de execução contratual, o prazo de entrega ({params.prazo_entrega_dias} dias úteis), "
            f"as condições de recebimento provisório e definitivo (art. 140) e a fiscalização (art. 117) "
            f"obedecerão integralmente ao disposto no Termo de Referência anexo a este Contrato."
        )

        # Cláusula 4 — Preço e Dotação Orçamentária
        builder.add_heading("Cláusula Quarta — Do Preço e da Dotação Orçamentária (Art. 92, V e VIII)")
        builder.add_paragraph(
            f"4.1. O valor total estimado da contratação é de {format_brl(valor_global)} (a ser consolidado "
            f"conforme valor final homologado na sessão pública), estando incluídas todas as despesas ordinárias "
            f"diretas e indiretas decorrentes da execução do objeto, tributos, encargos sociais, trabalhistas, "
            f"previdenciários, fiscais, fretes, seguros e demais custos necessários ao cumprimento integral do objeto."
        )
        builder.add_paragraph(
            f"4.2. As despesas decorrentes da presente contratação correrão à conta de recursos específicos "
            f"consignados no Orçamento Geral do Município para o exercício de {params.exercicio_financeiro}: "
            f"{params.dotacao_orcamentaria}."
        )

        # Cláusula 5 — Pagamento
        builder.add_heading("Cláusula Quinta — Das Condições de Pagamento (Art. 92, VI)")
        builder.add_paragraph(
            "5.1. O pagamento será realizado no prazo máximo de 30 (trinta) dias corridos contados da "
            "liquidação da despesa, mediante apresentação de Nota Fiscal eletrônica devidamente atestada "
            "pelo Fiscal do Contrato e comprovação de manutenção das condições de habilitação fiscal e trabalhista."
        )

        # Cláusula 6 — Reajuste e Reequilíbrio
        builder.add_heading("Cláusula Sexta — Do Reajuste e do Reequilíbrio Econômico-Financeiro (Art. 92, V e § 3º)")
        builder.add_paragraph(
            "6.1. Os preços inicialmente contratados são fixos e irreajustáveis no prazo de 01 (um) ano "
            "contado da data-base do orçamento estimado (Pesquisa de Preços — Peça 02). Após o interregno de "
            "um ano, os preços iniciais poderão ser reajustados mediante aplicação do Índice Nacional de Preços "
            "ao Consumidor Amplo (IPCA/IBGE), exclusivamente para as obrigações iniciadas e concluídas após a "
            "ocorrência da anualidade."
        )
        builder.add_paragraph(
            "6.2. O restabelecimento do equilíbrio econômico-financeiro poderá ser pleiteado na ocorrência "
            "de força maior, caso fortuito, fato do príncipe ou fatos imprevisíveis que inviabilizem a execução "
            "tal como pactuada (art. 124, inciso II, alínea 'd', da Lei nº 14.133/2021), mediante comprovação "
            "documental idônea."
        )

        # Cláusula 7 — Obrigações do Contratante e da Contratada
        builder.add_heading("Cláusula Sétima — Das Obrigações do Contratante e da Contratada (Art. 92, XIV e XVI)")
        builder.add_bullet_list(
            [
                "Obrigações do CONTRATANTE: exigir o cumprimento de todas as obrigações assumidas pela Contratada; receber o objeto nos prazos e condições estabelecidos no TR; notificar por escrito sobre vícios ou incorreções; acompanhar e fiscalizar a execução; efetuar o pagamento tempestivamente; e aplicar as sanções legais quando cabíveis.",
                "Obrigações da CONTRATADA: cumprir rigorosamente os prazos e especificações técnicas; responsabilizar-se pelos vícios e danos decorrentes do objeto (CDC); substituir às suas expensas bens/serviços rejeitados; manter durante toda a vigência todas as condições de habilitação (art. 92, XVI); cumprir reserva de cargos prevista em lei para pessoa com deficiência, reabilitado da Previdência Social ou aprendiz (art. 92, XVII); e arcar com todos os encargos trabalhistas, previdenciários e fiscais.",
            ]
        )

        # Cláusula 8 — Garantia Contratual
        builder.add_heading("Cláusula Oitava — Da Garantia de Execução (Art. 92, XII e Art. 96)")
        builder.add_paragraph(
            "8.1. A exigência de garantia de execução contratual (até 5% do valor inicial do contrato, nas "
            "modalidades caução em dinheiro/títulos, seguro-garantia ou fiança bancária — art. 96, § 1º) "
            "observará o disposto no Termo de Referência, permanecendo integral e irrenunciável a garantia "
            "legal dos bens e serviços fornecidos."
        )

        # Cláusula 9 — Infrações e Sanções
        builder.add_heading("Cláusula Nona — Das Infrações e Sanções Administrativas (Art. 92, XIV e Arts. 155–163)")
        builder.add_paragraph(
            "9.1. Pela inexecução total ou parcial do contrato, a Administração poderá, garantida a prévia "
            "defesa e o contraditório em processo administrativo próprio, aplicar à Contratada as sanções de "
            "advertência, multa (moratória de 0,5% ao dia e compensatória de até 30%), impedimento de licitar "
            "e contratar (até 3 anos) e declaração de inidoneidade (3 a 6 anos), nos termos dos arts. 155 a 163 "
            "da Lei nº 14.133/2021."
        )

        # Cláusula 10 — Extinção Contratual
        builder.add_heading("Cláusula Décima — Da Extinção Contratual (Art. 92, XIX e Arts. 137 a 139)")
        builder.add_paragraph(
            "10.1. O contrato se extingue quando cumpridas as obrigações de ambas as partes ou quando vencido "
            "o prazo nele estipulado, podendo ainda ser extinto antes do prazo por ato unilateral da "
            "Administração, de forma consensual ou por decisão arbitral/judicial, nas hipóteses dos arts. 137 "
            "a 139 da Lei nº 14.133/2021."
        )

        # Cláusula 11 — Fiscalização e Publicação no PNCP
        builder.add_heading("Cláusula Décima Primeira — Da Fiscalização e Publicação no PNCP (Art. 94 e Art. 117)")
        builder.add_paragraph(
            f"11.1. A fiscalização deste contrato será exercida por servidor designado pela "
            f"{prof.secretaria_demandante}, em atendimento ao art. 117 da Lei nº 14.133/2021."
        )
        builder.add_paragraph(
            "11.2. Incumbirá ao CONTRATANTE divulgar o presente instrumento no Portal Nacional de Contratações "
            "Públicas (PNCP), no prazo de 20 (vinte) dias úteis (licitação) ou 10 (dez) dias úteis (contratação "
            "direta) contados de sua assinatura, como condição indispensável para sua eficácia (art. 94 da Lei nº 14.133/2021)."
        )

        # Cláusula 12 — Foro
        builder.add_heading("Cláusula Décima Segunda — Do Foro (Art. 92, § 1º)")
        builder.add_paragraph(
            f"12.1. Fica eleito o Foro da Comarca de {prof.municipio_uf} para dirimir os litígios que "
            f"decorrerem da execução deste Termo de Contrato que não puderem ser compostos pela conciliação, "
            f"conforme art. 92, § 1º, da Lei nº 14.133/2021."
        )
        builder.add_paragraph(
            "E, por estarem assim justas e contratadas, as partes assinam o presente instrumento em 02 (duas) "
            "vias de igual teor e forma (ou assinatura eletrônica qualificada), na presença de 02 (duas) testemunhas."
        )

        builder.add_signature_block(
            [
                (prof.prefeito_nome, f"{prof.prefeito_cargo} — CONTRATANTE"),
                ("[REPRESENTANTE LEGAL DA EMPRESA]", "CONTRATADA — CNPJ [00.000.000/0001-00]"),
                (prof.secretario_nome, f"{prof.secretario_cargo} — Gestor / Testemunha 1"),
                (prof.agente_contratacao_nome, f"{prof.agente_contratacao_cargo} — Testemunha 2"),
            ]
        )

        out_path = self.output_path(state)
        builder.save(out_path)

        state.shared_context["minuta_contrato"] = {
            "clausulas": 12,
            "foro": prof.municipio_uf,
            "valor_global_estimado": valor_global,
        }

        summary = (
            f"Minuta do Contrato Administrativo gerada com todas as 12 cláusulas obrigatórias do Art. 92 "
            f"(objeto, vigência, dotação, pagamento, reajuste IPCA, sanções, PNCP Art. 94 e Foro de {prof.municipio_uf})."
        )
        log("success", f"Bot 8 concluído: {self.filename} gerado com sucesso.")
        return builder.preview_sections, summary, []
