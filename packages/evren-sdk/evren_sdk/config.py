"""Configuration for the EVREN SDK."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class EvrenConfig:
    """Runtime settings for EvrenClient with safe defaults and budget guards."""

    api_key: str = ""
    vision_token: str = ""
    llm_base_url: str = "https://evren-llmapi.ssyz.org.tr/v1"
    platform_url: str = "https://evren.ssyz.org.tr"
    demo_mode: bool = True
    max_calls_per_session: int = 50
    timeout_seconds: float = 60.0
    max_retries: int = 2

    @classmethod
    def from_env(cls) -> "EvrenConfig":
        """Load configuration from environment variables, falling back to demo mode if no key is set."""
        api_key = os.getenv("EVREN_API_KEY", "").strip()
        vision_token = os.getenv("EVREN_VISION_TOKEN", "").strip()
        raw_demo = os.getenv("DEMO_MODE", "").strip().lower()
        if raw_demo in {"true", "1", "yes"}:
            demo_mode = True
        elif raw_demo in {"false", "0", "no"}:
            demo_mode = not bool(api_key)
        else:
            demo_mode = not bool(api_key)

        return cls(
            api_key=api_key,
            vision_token=vision_token,
            llm_base_url=os.getenv("EVREN_LLM_BASE_URL", "https://evren-llmapi.ssyz.org.tr/v1").rstrip("/"),
            platform_url=os.getenv("EVREN_PLATFORM_URL", "https://evren.ssyz.org.tr").rstrip("/"),
            demo_mode=demo_mode,
            max_calls_per_session=int(os.getenv("MAX_API_CALLS_PER_SESSION", "50")),
            timeout_seconds=float(os.getenv("EVREN_TIMEOUT_SECONDS", "60.0")),
        )
