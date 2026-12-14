"""EPİAŞ Şeffaflık Platformu istemcisi.

Kimlik doğrulama: giris.epias.com.tr'den alınan TGT bileti, her veri isteğinde
`TGT` başlığıyla gönderilir. Bilet 2 saat geçerlidir; süresi dolmadan yenilenir.

Uç noktalar ve alan adları resmi Swagger şemasından alınmıştır:
https://seffaflik.epias.com.tr/electricity-service/technical/tr/swagger.json
"""

from __future__ import annotations

import time
from datetime import datetime, timedelta

import pandas as pd
import requests

from .config import TIMEZONE, epias_credentials

AUTH_URL = "https://giris.epias.com.tr/cas/v1/tickets"
BASE_URL = "https://seffaflik.epias.com.tr/electricity-service"

REALTIME_CONSUMPTION = "/v1/consumption/data/realtime-consumption"
MCP = "/v1/markets/dam/data/mcp"  # Piyasa Takas Fiyatı (PTF)

TGT_TTL_SECONDS = 2 * 60 * 60
TGT_REFRESH_MARGIN = 10 * 60
CHUNK_DAYS = 30  # bir istekte en fazla ~720 saatlik satır


class EpiasError(RuntimeError):
    pass


def _fmt(ts: datetime) -> str:
    """API'nin beklediği biçim: 2023-01-01T00:00:00+03:00"""
    ts = pd.Timestamp(ts)
    ts = ts.tz_localize(TIMEZONE) if ts.tzinfo is None else ts.tz_convert(TIMEZONE)
    return ts.isoformat(timespec="seconds")


class EpiasClient:
    def __init__(
        self,
        username: str | None = None,
        password: str | None = None,
        session: requests.Session | None = None,
        timeout: float = 30.0,
    ):
        if username is None or password is None:
            username, password = epias_credentials()
        self._username = username
        self._password = password
        self._session = session or requests.Session()
        self._timeout = timeout
        self._tgt: str | None = None
        self._tgt_expires = 0.0

    # --- kimlik doğrulama -------------------------------------------------
    def _get_tgt(self) -> str:
        if self._tgt and time.time() < self._tgt_expires - TGT_REFRESH_MARGIN:
            return self._tgt
        resp = self._session.post(
            AUTH_URL,
            data={"username": self._username, "password": self._password},
            headers={"Accept": "text/plain"},
            timeout=self._timeout,
        )
        if resp.status_code not in (200, 201) or not resp.text.startswith("TGT-"):
            raise EpiasError(f"TGT alınamadı (HTTP {resp.status_code}). Kullanıcı bilgilerini kontrol edin.")
        self._tgt = resp.text.strip()
        self._tgt_expires = time.time() + TGT_TTL_SECONDS
        return self._tgt

    # --- istek ------------------------------------------------------------
    def _post(self, path: str, body: dict) -> dict:
        for attempt in range(2):
            resp = self._session.post(
                BASE_URL + path,
                json=body,
                headers={"TGT": self._get_tgt(), "Accept": "application/json"},
                timeout=self._timeout,
            )
            if resp.status_code == 401 and attempt == 0:
                self._tgt = None  # bilet geçersizleşmiş, bir kez yenile
                continue
            if resp.status_code != 200:
                raise EpiasError(f"{path} HTTP {resp.status_code}: {resp.text[:200]}")
            return resp.json()
        raise EpiasError(f"{path} kimlik doğrulama başarısız")

    def _fetch_range(self, path: str, start: datetime, end: datetime) -> list[dict]:
        """[start, end) aralığını CHUNK_DAYS'lik parçalar halinde çeker."""
        start, end = pd.Timestamp(start), pd.Timestamp(end)
        items: list[dict] = []
        cursor = start
        while cursor < end:
            chunk_end = min(cursor + timedelta(days=CHUNK_DAYS), end)
            # API bitişi dahil sayar; bir sonraki parçayla çakışmasın diye 1 saat geri çek
            body = {"startDate": _fmt(cursor), "endDate": _fmt(chunk_end - timedelta(hours=1))}
            items.extend(self._post(path, body).get("items") or [])
            cursor = chunk_end
        return items

    # --- veri setleri -----------------------------------------------------
    def realtime_consumption(self, start: datetime, end: datetime) -> pd.DataFrame:
        """Saatlik gerçek zamanlı tüketim (MWh). Sütunlar: timestamp, consumption_mwh"""
        items = self._fetch_range(REALTIME_CONSUMPTION, start, end)
        df = pd.DataFrame(items, columns=["date", "consumption"])
        return _to_frame(df, {"consumption": "consumption_mwh"})

    def mcp(self, start: datetime, end: datetime) -> pd.DataFrame:
        """Saatlik Piyasa Takas Fiyatı. Sütunlar: timestamp, ptf_try, ptf_usd, ptf_eur"""
        items = self._fetch_range(MCP, start, end)
        df = pd.DataFrame(items, columns=["date", "price", "priceUsd", "priceEur"])
        return _to_frame(df, {"price": "ptf_try", "priceUsd": "ptf_usd", "priceEur": "ptf_eur"})


def _to_frame(df: pd.DataFrame, rename: dict[str, str]) -> pd.DataFrame:
    df = df.rename(columns={"date": "timestamp", **rename})
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert(TIMEZONE)
    return (
        df.drop_duplicates("timestamp")
        .sort_values("timestamp")
        .reset_index(drop=True)
    )
