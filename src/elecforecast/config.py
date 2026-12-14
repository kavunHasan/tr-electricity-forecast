"""Proje genelindeki ayarlar ve yollar."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
MODELS_DIR = PROJECT_ROOT / "models"

TIMEZONE = "Europe/Istanbul"

load_dotenv(PROJECT_ROOT / ".env")


def epias_credentials() -> tuple[str, str]:
    """EPİAŞ kullanıcı adı ve şifresini .env dosyasından okur."""
    user = os.getenv("EPIAS_USERNAME", "").strip()
    password = os.getenv("EPIAS_PASSWORD", "").strip()
    if not user or not password:
        raise RuntimeError(
            "EPIAS_USERNAME ve EPIAS_PASSWORD tanımlı değil. "
            ".env.example dosyasını .env olarak kopyalayıp doldurun."
        )
    return user, password
