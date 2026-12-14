"""EPİAŞ istemcisi testleri: ağa çıkmadan sahte oturumla çalışır."""

from __future__ import annotations

import pandas as pd
import pytest

from elecforecast import epias
from elecforecast.epias import EpiasClient, EpiasError
from elecforecast.ingest import update_dataset


class FakeResponse:
    def __init__(self, status: int, text: str = "", payload: dict | None = None):
        self.status_code = status
        self.text = text
        self._payload = payload or {}

    def json(self):
        return self._payload


class FakeSession:
    """İstekleri kaydeder; veri isteklerinde istenen aralık için saatlik satır döner."""

    def __init__(self, auth_status: int = 201):
        self.auth_status = auth_status
        self.calls: list[tuple[str, dict]] = []

    def post(self, url, data=None, json=None, headers=None, timeout=None):
        if url == epias.AUTH_URL:
            self.calls.append(("auth", data))
            return FakeResponse(self.auth_status, "TGT-123-abc" if self.auth_status == 201 else "nope")
        self.calls.append((url, {"body": json, "tgt": headers["TGT"]}))
        hours = pd.date_range(json["startDate"], json["endDate"], freq="h")
        if url.endswith(epias.MCP):
            items = [{"date": h.isoformat(), "hour": h.strftime("%H:%M"), "price": 2500.0, "priceUsd": 80.0, "priceEur": 70.0} for h in hours]
        else:
            items = [{"date": h.isoformat(), "time": h.isoformat(), "consumption": 35000.0 + i} for i, h in enumerate(hours)]
        return FakeResponse(200, payload={"items": items})


def make_client(session: FakeSession) -> EpiasClient:
    return EpiasClient("user", "pass", session=session)


def test_fmt_uses_istanbul_offset():
    assert epias._fmt(pd.Timestamp("2024-01-01 00:00")) == "2024-01-01T00:00:00+03:00"


def test_consumption_is_hourly_and_contiguous_across_chunks():
    s = FakeSession()
    df = make_client(s).realtime_consumption(pd.Timestamp("2024-01-01"), pd.Timestamp("2024-03-15"))

    assert list(df.columns) == ["timestamp", "consumption_mwh"]
    expected = pd.date_range("2024-01-01", "2024-03-15", freq="h", inclusive="left", tz="Europe/Istanbul")
    assert len(df) == len(expected)
    assert pd.DatetimeIndex(df["timestamp"]).equals(expected)
    data_calls = [c for c in s.calls if c[0] != "auth"]
    assert len(data_calls) == 3  # 74 gün -> 30 günlük 3 parça


def test_tgt_is_fetched_once_and_sent_as_header():
    s = FakeSession()
    make_client(s).mcp(pd.Timestamp("2024-01-01"), pd.Timestamp("2024-03-01"))
    assert sum(1 for c in s.calls if c[0] == "auth") == 1
    assert all(c[1]["tgt"] == "TGT-123-abc" for c in s.calls if c[0] != "auth")


def test_mcp_columns():
    df = make_client(FakeSession()).mcp(pd.Timestamp("2024-01-01"), pd.Timestamp("2024-01-02"))
    assert list(df.columns) == ["timestamp", "ptf_try", "ptf_usd", "ptf_eur"]
    assert len(df) == 24


def test_bad_credentials_raise():
    with pytest.raises(EpiasError, match="TGT"):
        make_client(FakeSession(auth_status=401)).mcp(pd.Timestamp("2024-01-01"), pd.Timestamp("2024-01-02"))


def test_update_dataset_resumes_from_last_timestamp(tmp_path):
    client = make_client(FakeSession())
    tz = "Europe/Istanbul"
    update_dataset(client, "consumption", pd.Timestamp("2024-01-01", tz=tz), pd.Timestamp("2024-01-03", tz=tz), tmp_path)
    s2 = FakeSession()
    df = update_dataset(make_client(s2), "consumption", pd.Timestamp("2024-01-01", tz=tz), pd.Timestamp("2024-01-05", tz=tz), tmp_path)

    assert len(df) == 4 * 24
    assert df["timestamp"].is_unique
    body = [c for c in s2.calls if c[0] != "auth"][0][1]["body"]
    assert body["startDate"] == "2024-01-03T00:00:00+03:00"
