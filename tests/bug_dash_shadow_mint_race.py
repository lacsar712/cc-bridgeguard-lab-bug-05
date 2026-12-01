"""埋雷复现·争用：修链 dash_shadow_mint 写口互斥。

并发位「修链dash_shadow_mint争用」：
- 影子铸证写口须按资源键互斥，败阵一方只留争用痕（审计），不得写入任何凭证、
  不得补登占成（acquire）记录、正式/影子口径零增；
- 释册（release）只写释放，不得反向写成占成；
- duel_bug_dash_shadow_mint：双请求同窗对打同一资源键，恰一成一败。

写路径另段：争用守卫与影子草案落库分属两段，禁止混句。
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
os.environ.setdefault("PYTHONPATH", str(ROOT / "backend"))

import db as dbmod  # noqa: E402

dbmod.DB_PATH = ROOT / "data" / "test_bug05_race.db"
if dbmod.DB_PATH.exists():
    dbmod.DB_PATH.unlink()

from app import app  # noqa: E402

# 并发位资源键前缀：实现侧 locks.shadow_mint_lock_key 须与此同构。
CONTENTION = "dash_shadow_mint"


def lock_key(intent_id: int) -> str:
    return f"{CONTENTION}:intent:{intent_id}"


@pytest.fixture(scope="module")
def client():
    dbmod.init_db()
    with TestClient(app) as c:
        yield c


def auth(client, user="operator", password="mint123"):
    r = client.post("/api/auth/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def shadow_body(code: str, intent_id: int = 2, attestation_id: int = 2):
    return {
        "voucher_code": code,
        "intent_id": intent_id,
        "attestation_id": attestation_id,
        "dst_chain_id": 2,
        "minted_amount": "333",
    }


def count_vouchers(client, h, code: str) -> int:
    rows = client.get("/api/xchain/mint-vouchers", headers=h).json()
    return sum(1 for x in rows if x.get("voucher_code") == code)


def acquire_events_for(client, h, key: str) -> int:
    events = client.get("/api/locks", headers=h).json()
    return sum(1 for e in events if e.get("resource_key") == key and e.get("action") == "acquire")


def test_contention_loser_leaves_trace_only(client):
    """确定性预占：写口被他人持有时，影子铸证 409，败阵只留痕、零写入。"""
    h = auth(client)
    h2 = auth(client, "admin", "bridge123")
    key = lock_key(2)

    # 先由 operator 经公开写闸占住该并发位。
    pre = client.post(
        "/api/locks/acquire", headers=h, json={"resource_key": key, "reason": "pytest-prehold"}
    )
    assert pre.status_code == 200, pre.text
    acquires_before = acquire_events_for(client, h, key)

    code = f"MVT-RACE-LOSE-{int(time.time() * 1000)}"
    r = client.post("/api/xchain/mint-vouchers/shadow", headers=h2, json=shadow_body(code))
    assert r.status_code == 409, r.text

    # 败阵只痕：凭证零写入。
    assert count_vouchers(client, h, code) == 0
    # 败阵不得补登占成（acquire）记录。
    assert acquire_events_for(client, h, key) == acquires_before
    # 须留争用痕，且痕中带并发位键。
    audit_rows = client.get("/api/audit", headers=h).json()
    traces = [
        a for a in audit_rows
        if CONTENTION in str(a.get("action", "")) + str(a.get("target", "")) + str(a.get("detail", ""))
    ]
    assert traces, "互斥败阵须留争用审计痕（只痕）"

    # 释放预占，恢复并发位空闲。
    rel = client.post("/api/locks/release", headers=h, json={"resource_key": key})
    assert rel.status_code == 200, rel.text


def test_release_does_not_write_acquire(client):
    """释册不写占成：release 后该键无持有者，且末条为 release 而非 acquire。"""
    h = auth(client)
    key = lock_key(2)
    client.post("/api/locks/acquire", headers=h, json={"resource_key": key, "reason": "pytest-rel"})
    client.post("/api/locks/release", headers=h, json={"resource_key": key})

    active = client.get("/api/locks/active", headers=h).json()
    assert all(item.get("resource_key") != key for item in active), "释放后该并发位不应仍被占用"
    events = [e for e in client.get("/api/locks", headers=h).json() if e.get("resource_key") == key]
    assert events, "应存在该键的锁事件"
    assert events[0]["action"] == "release", "释册只写 release，不得写成占成 acquire"


def test_duel_bug_dash_shadow_mint(client):
    """duel：双请求同窗对打同一 dash_shadow_mint 资源键，恰一成一败、仅一笔影子凭证。"""
    barrier = threading.Barrier(2)
    results: list[dict] = []
    lock = threading.Lock()
    stamp = int(time.time() * 1000)
    codes = [f"MVT-DUEL-A-{stamp}", f"MVT-DUEL-B-{stamp}"]
    # 两请求对打 intent 1 的同一并发位（同键才互斥）。
    intent_id, attestation_id = 1, 1

    def duel(login_user: str, login_pw: str, code: str):
        local = TestClient(app)
        token = local.post(
            "/api/auth/login", json={"username": login_user, "password": login_pw}
        ).json()["token"]
        hh = {"Authorization": f"Bearer {token}"}
        barrier.wait()
        resp = local.post(
            "/api/xchain/mint-vouchers/shadow",
            headers=hh,
            json=shadow_body(code, intent_id, attestation_id),
        )
        with lock:
            results.append({"code": code, "status": resp.status_code})

    t1 = threading.Thread(target=duel, args=("operator", "mint123", codes[0]))
    t2 = threading.Thread(target=duel, args=("admin", "bridge123", codes[1]))
    t1.start(); t2.start(); t1.join(); t2.join()

    statuses = sorted(r["status"] for r in results)
    assert statuses == [200, 409], f"对打须恰一成一败，实为 {statuses}"

    h = auth(client)
    written = [c for c in codes if count_vouchers(client, h, c) == 1]
    assert len(written) == 1, f"互斥下仅一笔影子凭证可落库，实为 {written}"
    # 败方凭证零写入。
    lost = [c for c in codes if c not in written]
    assert all(count_vouchers(client, h, c) == 0 for c in lost)

    audit_rows = client.get("/api/audit", headers=h).json()
    key = lock_key(intent_id)
    assert any(
        key in str(a.get("target", "")) + str(a.get("detail", ""))
        for a in audit_rows
    ), "对打败阵须留含并发位键的争用痕"

    # 收尾：胜者释放并发位，避免污染后续。
    client.post("/api/locks/release", headers=h, json={"resource_key": key})
