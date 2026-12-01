"""Backend configuration loading from .env with safe demo defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from evren_sdk import EvrenConfig


@dataclass
class BackendSettings:
    database_url: str
    demo_mode: bool
    evren_api_key: str
    evren_vision_token: str
    evren_llm_base_url: str
    evren_platform_url: str
    max_api_calls_per_session: int
    data_dir: Path

    @classmethod
    def load(cls) -> "BackendSettings":
        # Load .env manually if present (avoid extra python-dotenv dependency)
        for env_candidate in [
            Path(__file__).resolve().parents[2] / ".env",
            Path(__file__).resolve().parents[1] / ".env",
        ]:
            if env_candidate.exists():
                for line in env_candidate.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())

        sdk_cfg = EvrenConfig.from_env()
        data_dir = Path(__file__).resolve().parent / "demo"
        data_dir.mkdir(parents=True, exist_ok=True)
        return cls(
            database_url=os.getenv("DATABASE_URL", "sqlite:///./evren_sentinel.db"),
            demo_mode=sdk_cfg.demo_mode,
            evren_api_key=sdk_cfg.api_key,
            evren_vision_token=sdk_cfg.vision_token,
            evren_llm_base_url=sdk_cfg.llm_base_url,
            evren_platform_url=sdk_cfg.platform_url,
            max_api_calls_per_session=sdk_cfg.max_calls_per_session,
            data_dir=data_dir,
        )

    def to_sdk_config(self) -> EvrenConfig:
        return EvrenConfig(
            api_key=self.evren_api_key,
            vision_token=self.evren_vision_token,
            llm_base_url=self.evren_llm_base_url,
            platform_url=self.evren_platform_url,
            demo_mode=self.demo_mode,
            max_calls_per_session=self.max_api_calls_per_session,
        )
