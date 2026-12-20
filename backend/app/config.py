import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    data_dir: str = "./data"
    sync_pipeline: bool = False

    # Official PNCP & Compras.gov.br endpoints
    pncp_consulta_base_url: str = "https://pncp.gov.br/api/consulta/v1"
    pncp_api_base_url: str = "https://pncp.gov.br/api/pncp/v1"
    pncp_search_base_url: str = "https://pncp.gov.br/api/search"
    compras_gov_base_url: str = "https://dadosabertos.compras.gov.br"
    pncp_timeout_seconds: float = 12.0
    pncp_max_quotes_per_item: int = 6
    pncp_download_pdfs: bool = True

    # Optional LLM drafting enrichment (NEVER used for prices or suppliers)
    llm_provider: str = "none"  # "none" | "openai" | "gemini"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"

    @property
    def is_serverless(self) -> bool:
        return bool(os.environ.get("VERCEL") or self.sync_pipeline)

    @property
    def data_path(self) -> Path:
        if os.environ.get("VERCEL") and self.data_dir == "./data":
            base = Path("/tmp/licitacoes_14133_data")
        else:
            base = Path(self.data_dir)
            if not base.is_absolute():
                base = Path(__file__).resolve().parent.parent / base
        base.mkdir(parents=True, exist_ok=True)
        return base

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
