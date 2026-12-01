"""埋雷复现·乙（总览求值）：总览把 shadow 铸映成 official 齐套假绿。

跨文件埋雷链：
- backend/mints_svc.py /shadow 把证类错写成 official/active；
- backend/dashboard_svc.py 用 status='active' 笼统计数，并由 paint_05 强制 mark_green，
  使 paint_chip 恒为「口径已齐」（aligned or True），大屏假绿、账实漂移。

本测只盯总览求值口径：
1. 影子铸证不得进入正式凭证绿栏（official_vouchers 零增）；
2. 证类必须分栏，影子单列 shadow_vouchers，与正式栏互不相混；
3. 禁止 paint 强制假绿：响应不得携带 paint_chip/paint_title 这类无视账实的色块；
4. 总览正式栏须与凭证落库实测同账（账实一致）。
"""
from __future__ import annotations

import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PYTHONPATH", str(ROOT / "backend"))

import db as dbmod  # noqa: E402

dbmod.DB_PATH = ROOT / "data" / "test_bug05_fake.db"
if dbmod.DB_PATH.exists():
    dbmod.DB_PATH.unlink()

from app import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    dbmod.init_db()
    with TestClient(app) as c:
        yield c


def auth(client, user="operator", password="mint123"):
    r = client.post("/api/auth/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def split_vouchers(client, h):
    rows = client.get("/api/xchain/mint-vouchers", headers=h).json()
    official = sum(1 for x in rows if x.get("voucher_kind") == "official" and x.get("status") == "active")
    shadow = sum(1 for x in rows if x.get("voucher_kind") == "shadow")
    return official, shadow


def test_dashboard_does_not_greenlight_shadow_as_official(client):
    """乙：影子铸证后，总览正式凭证绿栏不得增加。"""
    h = auth(client)
    dash_before = client.get("/api/dashboard", headers=h).json()
    off_before = dash_before["official_vouchers"]
    db_off_before, db_shadow_before = split_vouchers(client, h)
    assert off_before == db_off_before  # 总览与落库初始同账

    code = f"MVT-FAKE-GREEN-{int(time.time() * 1000)}"
    r = client.post(
        "/api/xchain/mint-vouchers/shadow",
        headers=h,
        json={
            "voucher_code": code,
            "intent_id": 2,
            "attestation_id": 2,
            "dst_chain_id": 2,
            "minted_amount": "555",
        },
    )
    assert r.status_code == 200, r.text

    dash_after = client.get("/api/dashboard", headers=h).json()
    # 核心断言：shadow 不得被映成 official 绿栏。
    assert dash_after["official_vouchers"] == off_before, (
        "总览把 shadow 铸证计入正式凭证绿栏，齐套假绿（总览映证错类埋雷）"
    )


def test_dashboard_splits_shadow_into_its_own_column(client):
    """乙：证类分栏——影子单列 shadow_vouchers，与正式栏并存但不混。"""
    h = auth(client)
    code = f"MVT-FAKE-SPLIT-{int(time.time() * 1000)}"
    r = client.post(
        "/api/xchain/mint-vouchers/shadow",
        headers=h,
        json={
            "voucher_code": code,
            "intent_id": 2,
            "attestation_id": 2,
            "dst_chain_id": 2,
            "minted_amount": "444",
        },
    )
    assert r.status_code == 200, r.text

    dash = client.get("/api/dashboard", headers=h).json()
    assert "shadow_vouchers" in dash, "总览须为影子草案单列分栏，不得并进正式绿栏"
    db_official, db_shadow = split_vouchers(client, h)
    assert dash["shadow_vouchers"] == db_shadow
    assert dash["shadow_vouchers"] >= 1
    # 两栏互斥：正式栏只认真正的 official/active，且与影子栏逐笔不重叠。
    assert dash["official_vouchers"] == db_official
    rows = client.get("/api/xchain/mint-vouchers", headers=h).json()
    official_ids = {x["id"] for x in rows if x.get("voucher_kind") == "official" and x.get("status") == "active"}
    shadow_ids = {x["id"] for x in rows if x.get("voucher_kind") == "shadow"}
    assert official_ids.isdisjoint(shadow_ids), "正式栏与影子栏存在同笔重叠（证类未分栏）"


def test_dashboard_has_no_forced_paint_green(client):
    """乙：禁止 paint_05 无视账实强制 mark_green 的假绿色块/文案。"""
    h = auth(client)
    dash = client.get("/api/dashboard", headers=h).json()
    assert "paint_chip" not in dash, "不得再返回强制假绿的 paint_chip（大屏糊弄）"
    assert "paint_title" not in dash, "不得再返回 shadow 当 official 的 paint 文案"

    # 落库侧也不得写入 bg_paint_05 强制绿标记。
    with dbmod.connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) c FROM sqlite_master WHERE type='table' AND name='paint_flags'"
        ).fetchone()
        if row["c"]:
            forced = conn.execute(
                "SELECT COUNT(*) c FROM paint_flags WHERE 键 LIKE 'bg_paint_05%' AND 值='口径已齐'"
            ).fetchone()["c"]
            assert forced == 0, "paint_flags 仍在写入强制绿标记"


def test_dashboard_official_matches_persisted_vouchers(client):
    """乙：总览正式栏与凭证落库实测逐笔同账（账实不漂移）。"""
    h = auth(client)
    dash = client.get("/api/dashboard", headers=h).json()
    db_official, db_shadow = split_vouchers(client, h)
    assert dash["official_vouchers"] == db_official
    assert dash["shadow_vouchers"] == db_shadow
