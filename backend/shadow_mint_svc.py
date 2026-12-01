"""影子铸证写路径旁路服务（缺陷「总览映证错类埋雷」专项）。

职责边界（修链 dash_shadow_mint）：
- 与正式铸证（mints_svc.mint_official）分口，禁止混用；
- 争用守卫（写闸资源键）与影子草案落库分两段实现，禁止混句；
- 影子铸证只能落 voucher_kind='shadow' / status='draft'，绝不写正式（official/active）口径；
- 互斥败阵只留争用痕（审计），凭证零写入、不补登占成；释册只写 release，不写占成。

并发位资源键：dash_shadow_mint:intent:{intent_id}
"""
from __future__ import annotations

import sqlite3
import time

from fastapi import HTTPException

from db import audit, connect, record_change, row_to_dict
from locks import release, try_acquire

# 并发位标识：修链 dash_shadow_mint 争用（与 tests/bug_dash_shadow_mint_race.py 同构）。
CONTENTION_SLUG = "dash_shadow_mint"


def shadow_mint_lock_key(intent_id: int) -> str:
    """按锁定意图切分的写闸资源键。"""
    return f"{CONTENTION_SLUG}:intent:{intent_id}"


# ------------------------------------------------------------------ #
# 第一段：争用守卫（写闸）。只判占成/释放，不触碰铸证落库。
# ------------------------------------------------------------------ #
def acquire_shadow_slot(conn: sqlite3.Connection, intent_id: int, holder: str) -> bool:
    return try_acquire(conn, shadow_mint_lock_key(intent_id), holder, "影子铸证写路径")


def release_shadow_slot(conn: sqlite3.Connection, intent_id: int, holder: str) -> None:
    release(conn, shadow_mint_lock_key(intent_id), holder)


def record_contention_trace(conn: sqlite3.Connection, intent_id: int, holder: str) -> None:
    """互斥败阵只痕：独立落一条审计，不写凭证、不补登占成。"""
    audit(
        conn,
        holder,
        f"{CONTENTION_SLUG}.blocked",
        shadow_mint_lock_key(intent_id),
        f"影子铸证写闸争用败阵，仅留痕零写入（holder={holder}）",
    )


# ------------------------------------------------------------------ #
# 第二段：影子草案落库。证类分栏，禁 shadow 绿。
# ------------------------------------------------------------------ #
def create_shadow_mint(
    *,
    voucher_code: str,
    intent_id: int,
    attestation_id: int,
    dst_chain_id: int,
    minted_amount: str,
    note: str,
    user: dict,
) -> dict:
    holder = user["username"]
    # 显式立即事务：跨连接对打时由 SQLite 写锁串行化，配合写闸判定确定性地一成一败。
    conn = connect()
    conn.isolation_level = None
    conn.execute("PRAGMA busy_timeout=8000")
    try:
        try:
            conn.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError as exc:  # 他人正持写锁
            conn.rollback()
            _trace_only(intent_id, holder)
            raise HTTPException(409, f"影子铸证写路径争用：{shadow_mint_lock_key(intent_id)}") from exc

        # 证号去重（与正式口同表唯一约束保持一致）。
        if conn.execute(
            "SELECT id FROM mint_vouchers WHERE voucher_code=?", (voucher_code,)
        ).fetchone():
            conn.rollback()
            raise HTTPException(409, "凭证号重复")

        # 第一段守卫：败阵则回滚整笔，只留争用痕，凭证与占成零增。
        if not acquire_shadow_slot(conn, intent_id, holder):
            conn.rollback()
            _trace_only(intent_id, holder)
            raise HTTPException(409, f"影子铸证写路径资源被占用：{shadow_mint_lock_key(intent_id)}")

        # 第二段落库：影子草案分栏，禁写 official/active。
        cur = conn.execute(
            "INSERT INTO mint_vouchers(voucher_code,intent_id,attestation_id,voucher_kind,status,dst_chain_id,"
            "minted_amount,minted_at,minted_by,note) VALUES(?,?,?,?,?,?,?,?,?,?)",
            (
                voucher_code,
                intent_id,
                attestation_id,
                "shadow",
                "draft",
                dst_chain_id,
                minted_amount,
                time.time(),
                holder,
                note,
            ),
        )
        voucher_id = cur.lastrowid
        audit(conn, holder, "mint.shadow", voucher_code, minted_amount)
        record_change(conn, "mint_vouchers", voucher_id, "voucher_kind", "", "shadow", holder)
        conn.commit()
        return row_to_dict(conn.execute("SELECT * FROM mint_vouchers WHERE id=?", (voucher_id,)).fetchone())
    finally:
        conn.close()


def _trace_only(intent_id: int, holder: str) -> None:
    """回滚后在独立事务里补争用痕，保证「只痕」可落库不被一并回滚。"""
    trace_conn = connect()
    try:
        record_contention_trace(trace_conn, intent_id, holder)
        trace_conn.commit()
    finally:
        trace_conn.close()
