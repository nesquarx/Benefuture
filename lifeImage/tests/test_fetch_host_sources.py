"""Unit tests for `tools/fetch_host_sources.py` (no network calls required)."""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import fetch_host_sources as fhs


class _FakeHeaders:
    def __init__(self, ctype: str):
        self._ctype = ctype

    def get(self, key: str, default: str = "") -> str:
        return self._ctype if key.lower() == "content-type" else default


class _FakeResp(io.BytesIO):
    def __init__(self, data: bytes, status: int = 200, ctype: str = "application/json"):
        super().__init__(data)
        self.status = status
        self.headers = _FakeHeaders(ctype)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_dry_run_and_filter_targets():
    targets = fhs.build_targets()
    assert len(targets) >= 20
    sub = fhs.filter_targets(targets, "dhs,ilostat")
    assert {t["source"] for t in sub} == {"dhs", "ilostat"}
    dry = fhs.run_fetch(sources="dhs,ilostat", dry_run=True)
    assert dry["dry_run"] is True and dry["target_count"] == len(sub)


def test_mock_fetch_writes_verbatim_payloads_and_summary(tmp_path):
    def fake_open(req, timeout=30.0):
        url = req.full_url
        if "format=.csv" in url or "format=csv" in url:
            return _FakeResp(b"ref_area,time,obs_value\nIND,2024,42.5\n", ctype="text/csv")
        return _FakeResp(json.dumps({"url": url, "ok": True}).encode("utf-8"))

    summary = fhs.run_fetch(
        out_dir=tmp_path / "host",
        sources="faostat,ilostat",
        workers=2,
        retries=1,
        opener=fake_open,
    )
    assert summary["failed"] == 0
    assert summary["succeeded"] == 4
    assert (tmp_path / "host" / "fetch_summary.json").exists()
    fao = json.loads((tmp_path / "host" / "faostat" / "domains.json").read_text(encoding="utf-8"))
    assert fao["source"] == "faostat" and fao["data"]["ok"] is True
    ilo_meta = json.loads((tmp_path / "host" / "ilostat" / "emp_temp_sex_ocu_nb_a.meta.json").read_text(encoding="utf-8"))
    assert ilo_meta["file"] == "emp_temp_sex_ocu_nb_a.csv"
    assert (tmp_path / "host" / "ilostat" / "emp_temp_sex_ocu_nb_a.csv").exists()
