import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    app_name: str = "HPC AI Sales Agent"
    data_dir: Path = BASE_DIR / "data"
    database_url: str = ""
    cors_origins: str = "http://localhost:5173"

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"

    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chunk_size: int = 800
    chunk_overlap: int = 120
    top_k: int = 4

    # HPC / scheduler
    execution_backend: str = "auto"  # auto | local | mpi | slurm
    max_concurrent_jobs: int = 2
    total_cores: int = os.cpu_count() or 2
    mpi_max_ranks: int = 4
    mpirun_path: str = "mpirun"
    mpirun_extra_args: str = ""  # e.g. "--mca btl self,vader"
    slurm_partition: str = "compute"

    # Twilio
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    public_base_url: str = ""  # public URL Twilio can reach, e.g. ngrok
    twilio_validate_signature: bool = True
    call_window_start_hour: int = 9
    call_window_end_hour: int = 21
    call_poll_seconds: int = 30

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{self.data_dir / 'app.db'}"

    @property
    def uploads_dir(self) -> Path:
        return self.data_dir / "uploads"

    @property
    def indexes_dir(self) -> Path:
        return self.data_dir / "indexes"

    @property
    def twilio_enabled(self) -> bool:
        return bool(self.twilio_account_sid and self.twilio_auth_token and self.twilio_from_number)


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    for d in (s.data_dir, s.uploads_dir, s.indexes_dir):
        d.mkdir(parents=True, exist_ok=True)
    return s
