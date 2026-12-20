from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Optional

from app.config import settings
from app.models import InstitutionalProfile, ProcessState


class StorageManager:
    """Manages persistent storage for the default institutional profile, coat of arms, and process runs."""

    def __init__(self) -> None:
        self.root = settings.data_path
        self.profile_dir = self.root / "profile"
        self.processes_dir = self.root / "processes"
        self.profile_dir.mkdir(parents=True, exist_ok=True)
        self.processes_dir.mkdir(parents=True, exist_ok=True)
        self.profile_file = self.profile_dir / "default_profile.json"

    def get_default_profile(self) -> InstitutionalProfile:
        if self.profile_file.exists():
            try:
                data = json.loads(self.profile_file.read_text(encoding="utf-8"))
                return InstitutionalProfile(**data)
            except Exception:
                pass
        default = InstitutionalProfile()
        self.save_default_profile(default)
        return default

    def save_default_profile(self, profile: InstitutionalProfile) -> InstitutionalProfile:
        self.profile_file.write_text(
            profile.model_dump_json(indent=2),
            encoding="utf-8",
        )
        return profile

    def save_brasao(self, filename: str, content: bytes) -> str:
        ext = Path(filename).suffix.lower()
        if ext not in {".png", ".jpg", ".jpeg"}:
            raise ValueError("Formato de brasão inválido. Utilize arquivos PNG ou JPG.")
        # Clean previous brasões
        for existing in self.profile_dir.glob("brasao_oficial.*"):
            existing.unlink(missing_ok=True)
        target_name = f"brasao_oficial{ext}"
        target_path = self.profile_dir / target_name
        target_path.write_bytes(content)

        profile = self.get_default_profile()
        profile.brasao_filename = target_name
        self.save_default_profile(profile)
        return target_name

    def get_brasao_path(self, filename: Optional[str] = None) -> Optional[Path]:
        if filename:
            candidate = self.profile_dir / Path(filename).name
            if candidate.exists():
                return candidate
        for ext in (".png", ".jpg", ".jpeg"):
            candidate = self.profile_dir / f"brasao_oficial{ext}"
            if candidate.exists():
                return candidate
        return None

    def get_process_dir(self, process_id: str) -> Path:
        pdir = self.processes_dir / process_id
        pdir.mkdir(parents=True, exist_ok=True)
        (pdir / "anexos_pncp").mkdir(parents=True, exist_ok=True)
        return pdir

    def get_anexos_dir(self, process_id: str) -> Path:
        adir = self.get_process_dir(process_id) / "anexos_pncp"
        adir.mkdir(parents=True, exist_ok=True)
        return adir

    def save_process_state(self, state: ProcessState) -> None:
        pdir = self.get_process_dir(state.process_id)
        state_file = pdir / "state.json"
        state_file.write_text(state.model_dump_json(indent=2), encoding="utf-8")

    def load_process_state(self, process_id: str) -> Optional[ProcessState]:
        state_file = self.processes_dir / process_id / "state.json"
        if not state_file.exists():
            return None
        try:
            data = json.loads(state_file.read_text(encoding="utf-8"))
            return ProcessState(**data)
        except Exception:
            return None

    def list_processes(self) -> list[dict]:
        items: list[dict] = []
        if not self.processes_dir.exists():
            return items
        for pdir in sorted(self.processes_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            state_file = pdir / "state.json"
            if not state_file.exists():
                continue
            try:
                data = json.loads(state_file.read_text(encoding="utf-8"))
                items.append(
                    {
                        "process_id": data.get("process_id"),
                        "numero_processo": data.get("params", {}).get("numero_processo"),
                        "objeto_consolidado": data.get("objeto_consolidado"),
                        "status": data.get("status"),
                        "created_at": data.get("created_at"),
                        "total_itens": len(data.get("items", [])),
                        "valor_global_estimado": (data.get("pricing") or {}).get("valor_global_estimado", 0.0),
                        "zip_ready": data.get("zip_ready", False),
                    }
                )
            except Exception:
                continue
        return items[:25]

    def delete_process(self, process_id: str) -> bool:
        pdir = self.processes_dir / process_id
        if pdir.exists():
            shutil.rmtree(pdir, ignore_errors=True)
            return True
        return False


storage = StorageManager()
