"""守卫台总览。

求值口径（缺陷「总览映证错类埋雷」修复后）：
- 证类必分栏：正式栏只认 voucher_kind='official' AND status='active'；
- 影子草案单列 shadow_vouchers（voucher_kind='shadow'），禁 shadow 绿、禁并入正式栏；
- 总览只投影已落库的真实口径，不做任何强制刷绿（无 paint/mark_green）。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends

from auth import current_user
from db import PRODUCT_META, connect
from models import H3_CANDIDATES, SKELETON

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])

# 中控求值配置：声明各栏的证类归属，看板与跑批统一据此投影，禁灰度开关。
EVAL_RULES = {
    "official_vouchers": "voucher_kind='official' AND status='active'",
    "shadow_vouchers": "voucher_kind='shadow'",
    "shadow_green_allowed": False,
}


@router.get("")
def dashboard(user=Depends(current_user)):
    with connect() as conn:
        def c(sql: str, args=()) -> int:
            return conn.execute(sql, args).fetchone()[0]

        intents_by = {
            r["status"]: r["c"]
            for r in conn.execute("SELECT status, COUNT(*) c FROM lock_intents GROUP BY status").fetchall()
        }
        return {
            "product": PRODUCT_META["name"],
            "domain": PRODUCT_META["domain"],
            "sub": PRODUCT_META["sub"],
            "skeleton": SKELETON,
            "h3_candidates": list(H3_CANDIDATES),
            "eval_rules": EVAL_RULES,
            "chains": c("SELECT COUNT(*) FROM chains"),
            "bridges": c("SELECT COUNT(*) FROM bridges"),
            "lock_intents": c("SELECT COUNT(*) FROM lock_intents"),
            "intents_by_status": intents_by,
            "sealed_witnesses": c("SELECT COUNT(*) FROM attestations WHERE status='sealed'"),
            "draft_witnesses": c("SELECT COUNT(*) FROM attestations WHERE status='draft'"),
            # 证类分栏：正式绿栏只认真正的 official/active。
            "official_vouchers": c(
                "SELECT COUNT(*) FROM mint_vouchers WHERE voucher_kind='official' AND status='active'"
            ),
            # 影子草案单列，仅作草案展示，不计正式账、不刷绿。
            "shadow_vouchers": c(
                "SELECT COUNT(*) FROM mint_vouchers WHERE voucher_kind='shadow'"
            ),
            "active_challenges": c("SELECT COUNT(*) FROM challenge_locks WHERE status='active'"),
            "posted_redeems": c("SELECT COUNT(*) FROM redeem_books WHERE status='posted'"),
            "origin_released": c("SELECT COUNT(*) FROM release_orders WHERE status='released'"),
            "relayers_online": c("SELECT COUNT(*) FROM relayers WHERE status='online'"),
        }
