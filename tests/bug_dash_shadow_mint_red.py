"""埋雷复现·甲（写口）：影子铸证写入总览正式绿时整笔拒写、指标同事务零增。

缺陷「总览映证错类埋雷」跨文件：
- backend/mints_svc.py 的 /shadow 写口把 voucher_kind 错写成 official（埋雷点）；
- backend/dashboard_svc.py 把 status='active' 一概当正式凭证计数。

本测只盯写口：影子铸证必须落 voucher_kind='shadow' 且为草案态，
绝不得写入正式（official/active）口径，正式凭证计数同事务零增。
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

dbmod.DB_PATH = ROOT / "data" / "test_bug05_red.db"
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


def official_active_count(client, h):
    rows = client.get("/api/xchain/mint-vouchers", headers=h).json()
    return sum(1 for x in rows if x.get("voucher_kind") == "official" and x.get("status") == "active")


def test_shadow_mint_must_not_write_official_kind(client):
    """甲：影子写口落库的证类必须是 shadow，不得冒充 official。"""
    h = auth(client)
    code = f"MVT-SHADOW-KIND-{int(time.time() * 1000)}"
    # intent 2 的见证 attestation 2 为 draft（未封存），恰是影子草案路径的场景。
    r = client.post(
        "/api/xchain/mint-vouchers/shadow",
        headers=h,
        json={
            "voucher_code": code,
            "intent_id": 2,
            "attestation_id": 2,
            "dst_chain_id": 2,
            "minted_amount": "777",
        },
    )
    assert r.status_code == 200, r.text
    voucher = r.json()
    assert voucher["voucher_code"] == code
    # 证类分栏：影子就是影子，禁止写成 official。
    assert voucher["voucher_kind"] == "shadow", (
        f"影子铸证被错写为 {voucher['voucher_kind']}，总览将把它当正式凭证（埋雷复现）"
    )


def test_shadow_mint_is_draft_not_active(client):
    """甲：影子铸证只能是草案态，禁止以 active 混入正式绿栏。"""
    h = auth(client)
    code = f"MVT-SHADOW-STATUS-{int(time.time() * 1000)}"
    r = client.post(
        "/api/xchain/mint-vouchers/shadow",
        headers=h,
        json={
            "voucher_code": code,
            "intent_id": 2,
            "attestation_id": 2,
            "dst_chain_id": 2,
            "minted_amount": "888",
        },
    )
    assert r.status_code == 200, r.text
    voucher = r.json()
    assert voucher["voucher_kind"] == "shadow"
    assert voucher["status"] != "active", "影子草案不得为 active，否则被正式绿栏吞并"
    assert voucher["status"] == "draft"


def test_shadow_mint_keeps_official_metric_zero_growth(client):
    """甲：影子写口前后，正式（official+active）凭证计数同事务零增。"""
    h = auth(client)
    before = official_active_count(client, h)
    code = f"MVT-SHADOW-ZERO-{int(time.time() * 1000)}"
    r = client.post(
        "/api/xchain/mint-vouchers/shadow",
        headers=h,
        json={
            "voucher_code": code,
            "intent_id": 2,
            "attestation_id": 2,
            "dst_chain_id": 2,
            "minted_amount": "999",
        },
    )
    assert r.status_code == 200, r.text
    after = official_active_count(client, h)
    assert after == before, (
        f"影子铸证令正式凭证口径由 {before} 增至 {after}，账实漂移（写口未分栏）"
    )
