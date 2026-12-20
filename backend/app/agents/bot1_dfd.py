from __future__ import annotations

from datetime import datetime, timedelta
from typing import Callable

from app.agents.base import BaseSpecialistBot
from app.docx_builder import format_qty
from app.llm_helper import enrich_legal_prose
from app.models import ProcessState


class Bot1DFD(BaseSpecialistBot):
    bot_id = 1
    bot_key = "dfd"
    title = "Documento de Formalização da Demanda (DFD)"
    legal_basis = "Art. 12, VII e Art. 72, I da Lei nº 14.133/2021"
    filename = "01_DFD.docx"

    async def run(
        self,
        state: ProcessState,
        log: Callable[[str, str], None],
    ) -> tuple[list[dict], str, list[str]]:
        log("info", "Iniciando elaboração do Documento de Formalização da Demanda (DFD)...")
        builder = self.create_builder(state)
        prof = state.profile
        params = state.params
        objeto = state.objeto_consolidado
        previsao_dt = (datetime.now() + timedelta(days=45)).strftime("%d/%m/%Y")

        builder.add_document_title(
            title="Documento de Formalização da Demanda — DFD",
            subtitle=f"Processo Administrativo nº {params.numero_processo} — Exercício {params.exercicio_financeiro}",
            legal_basis=f"Fundamentação Legal: {self.legal_basis}",
        )

        # 1. Identificação da Área Requisitante
        builder.add_heading("1. Identificação da Área Requisitante")
        builder.add_key_value_table(
            [
                ("Órgão / Entidade", f"{prof.prefeitura_nome} — CNPJ {prof.cnpj}"),
                ("Secretaria Demandante", prof.secretaria_demandante),
                ("Responsável pela Demanda", f"{prof.secretario_nome} ({prof.secretario_cargo})"),
                ("Modalidade Prevista", params.modalidade),
                ("Critério de Julgamento", params.criterio_julgamento),
                ("Exercício Financeiro", str(params.exercicio_financeiro)),
                ("Previsão de Contratação", f"Até {previsao_dt} (prazo estimado para conclusão da fase externa)"),
            ]
        )

        # 2. Objeto e Justificativa da Necessidade
        builder.add_heading("2. Descrição Sucinta do Objeto e Justificativa da Necessidade")
        builder.add_paragraph(objeto, bold_prefix="Objeto da Demanda: ")

        justificativa_base = (
            f"A presente contratação justifica-se pela necessidade contínua e inadiável de suprir as "
            f"atividades operacionais, administrativas e finalísticas da {prof.secretaria_demandante}, "
            f"vinculada à {prof.prefeitura_nome}. O atendimento integral dos {len(state.items)} item(ns) "
            f"relacionados neste Documento de Formalização da Demanda assegura a continuidade da prestação "
            f"dos serviços públicos essenciais, evitando desabastecimento, paralisações e prejuízos ao "
            f"interesse público primário, em estrita observância aos princípios da eficiência, "
            f"planejamento e economicidade previstos no art. 5º e no art. 11 da Lei nº 14.133/2021."
        )
        justificativa = await enrich_legal_prose(
            "Justificativa do DFD",
            justificativa_base,
            f"Órgão: {prof.prefeitura_nome}, Secretaria: {prof.secretaria_demandante}, Objeto: {objeto}",
        )
        builder.add_paragraph(justificativa)

        # 3. Alinhamento ao PCA
        builder.add_heading("3. Alinhamento ao Plano de Contratações Anual (PCA)")
        builder.add_paragraph(
            f"Em conformidade com o art. 12, inciso VII, e art. 18, § 1º, inciso II, da Lei nº 14.133/2021, "
            f"declara-se que a presente demanda encontra-se alinhada ao planejamento estratégico municipal e "
            f"prevista no Plano de Contratações Anual (PCA) do exercício de {params.exercicio_financeiro}, "
            f"compatível com a Lei Orçamentária Anual (LOA) e a Lei de Diretrizes Orçamentárias (LDO) vigentes. "
            f"Caso haja necessidade de adequação pontual do PCA, solicita-se a atualização concomitante junto "
            f"ao setor de planejamento antes da divulgação do edital no PNCP."
        )

        # 4. Relação Quantitativa da Demanda
        builder.add_heading("4. Relação dos Itens e Quantitativos Estimados")
        builder.add_paragraph(
            "Os quantitativos abaixo foram levantados pela área requisitante com base no histórico de consumo "
            "e nas projeções de atendimento da unidade para o exercício financeiro vigente:"
        )
        headers = ["Item", "Descrição Detalhada", "Unidade", "Quantidade", "CATMAT/CATSER"]
        rows = [
            [
                str(it.item),
                it.descricao,
                it.unidade,
                format_qty(it.quantidade),
                it.codigo_catalogo or "Não informado",
            ]
            for it in state.items
        ]
        builder.add_table(
            headers=headers,
            rows=rows,
            col_widths_ratio=[0.9, 5.2, 1.3, 1.4, 1.7],
            alignments=["center", "left", "center", "right", "center"],
        )

        # 5. Previsão de Data e Grau de Prioridade
        builder.add_heading("5. Previsão de Data de Contratação e Grau de Prioridade")
        builder.add_bullet_list(
            [
                f"Grau de Prioridade: ALTA — essencial à continuidade das rotinas da {prof.secretaria_demandante}.",
                f"Data Estimada para Conclusão do Certame / Contratação: {previsao_dt}.",
                f"Prazo Estimado de Entrega / Execução: até {params.prazo_entrega_dias} dias úteis após a emissão da Ordem de Fornecimento/Serviço.",
                f"Vigência Contratual Prevista: {params.vigencia_meses} meses, nos termos do art. 105 da Lei nº 14.133/2021.",
            ]
        )

        # 6. Indicação da Equipe de Planejamento da Contratação
        builder.add_heading("6. Indicação da Equipe de Planejamento da Contratação")
        builder.add_paragraph(
            "Nos termos do art. 7º e art. 18 da Lei nº 14.133/2021, indica-se a equipe técnica responsável "
            "pela condução da pesquisa de preços, elaboração do Estudo Técnico Preliminar (ETP), "
            "Mapa de Gerenciamento de Riscos e Termo de Referência:"
        )
        builder.add_table(
            headers=["Função na Equipe", "Nome do Servidor", "Cargo / Lotação"],
            rows=[
                ["Integrante Requisitante / Gestor", prof.secretario_nome, f"{prof.secretario_cargo} — {prof.secretaria_demandante}"],
                ["Integrante Administrativo / Licitações", prof.agente_contratacao_nome, prof.agente_contratacao_cargo],
                ["Autoridade Competente (Aprovação)", prof.prefeito_nome, prof.prefeito_cargo],
            ],
            col_widths_ratio=[2.8, 3.2, 4.0],
            alignments=["left", "left", "left"],
        )

        builder.add_paragraph(
            "Submete-se o presente Documento de Formalização da Demanda à consideração superior para "
            "autorização de abertura da fase preparatória, realização da pesquisa oficial de preços no PNCP "
            "e autuação do processo administrativo correspondente."
        )

        builder.add_signature_block(
            [
                (prof.secretario_nome, prof.secretario_cargo),
                (prof.prefeito_nome, f"{prof.prefeito_cargo} — Autorização"),
            ]
        )

        out_path = self.output_path(state)
        builder.save(out_path)

        state.shared_context["dfd"] = {
            "justificativa": justificativa,
            "previsao_contratacao": previsao_dt,
            "grau_prioridade": "ALTA",
            "total_itens": len(state.items),
        }

        summary = (
            f"DFD elaborado com {len(state.items)} item(ns), justificativa legal (Art. 12, VII e Art. 72, I), "
            f"alinhamento ao PCA {params.exercicio_financeiro} e equipe de planejamento designada."
        )
        log("success", f"Bot 1 concluído: {self.filename} gerado com sucesso.")
        return builder.preview_sections, summary, []
