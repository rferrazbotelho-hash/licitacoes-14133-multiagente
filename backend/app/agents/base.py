from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from app.docx_builder import OfficialDocxBuilder
from app.models import ProcessState
from app.storage import storage


def infer_object_summary(state: ProcessState) -> str:
    if state.params.objeto_resumido and state.params.objeto_resumido.strip():
        return state.params.objeto_resumido.strip()

    descs = [it.descricao.strip() for it in state.items if it.descricao.strip()]
    if not descs:
        return "Aquisição de bens e/ou contratação de serviços para atendimento das demandas municipais"
    if len(descs) == 1:
        return f"Aquisição/Contratação de {descs[0]}"
    if len(descs) <= 3:
        return f"Aquisição/Contratação de {', '.join(descs[:-1])} e {descs[-1]}"
    return (
        f"Aquisição/Contratação de {descs[0]}, {descs[1]} e demais itens correlatos "
        f"(total de {len(descs)} itens), para atendimento às demandas da "
        f"{state.profile.secretaria_demandante}"
    )


class BaseSpecialistBot(ABC):
    bot_id: int
    bot_key: str
    title: str
    legal_basis: str
    filename: str

    def create_builder(self, state: ProcessState) -> OfficialDocxBuilder:
        brasao_path = storage.get_brasao_path(state.profile.brasao_filename)
        return OfficialDocxBuilder(
            profile=state.profile,
            process_number=state.params.numero_processo,
            brasao_path=brasao_path,
            emission_date=datetime.now(),
        )

    def output_path(self, state: ProcessState) -> Path:
        return storage.get_process_dir(state.process_id) / self.filename

    @abstractmethod
    async def run(
        self,
        state: ProcessState,
        log: Callable[[str, str], None],
    ) -> tuple[list[dict], str, list[str]]:
        """
        Executes the specialist bot, writes its .docx artifact to disk, updates state.shared_context,
        and returns (preview_sections, short_summary, warnings).
        """
        raise NotImplementedError
