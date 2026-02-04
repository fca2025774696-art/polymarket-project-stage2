import os
import time
import requests
from web3 import Web3
from dotenv import load_dotenv
from datetime import datetime

# 数据库与工具
from src.db.schema import init_db
from src.db.store import upsert_market, get_sync_state, update_sync_state

# 加载环境变量
load_dotenv()

# ======================
# 全局配置（按你的项目）
# ======================
RPC_URL = os.getenv("RPC_URL")
DB_PATH = os.getenv("DB_PATH", "./data/indexer.db")
POLY_API_BASE = "https://gamma-api.polymarket.com/query"
USDC_ADDRESS = "0x2791Bca1f2de4663ED7a18BAF5671a94233616ff7"  # Polygon USDC

# 初始化
w3 = Web3(Web3.HTTPProvider(RPC_URL))
conn = init_db(DB_PATH)

# ======================
# 任务 A：Market Discovery Service（完整实现）
# ======================

def fetch_markets_from_api(event_slug=None):
    """步骤 1：从 Polymarket Gamma API 获取市场列表"""
    try:
        if event_slug:
            url = f"{POLY_API_BASE}/events/{event_slug}/markets"
        else:
            url = f"{POLY_API_BASE}/markets"
        
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"[API] 获取市场失败: {e}")
        return []

def parse_single_market(market):
    """步骤 2：解析单个市场数据（完全按你文档要求）"""
    try:
        clob_token_ids = market.get("clobTokenIds", [])
        yes_token_id = clob_token_ids[0] if len(clob_token_ids) >= 1 else ""
        no_token_id = clob_token_ids[1] if len(clob_token_ids) >= 2 else ""

        return {
            "slug": market.get("slug", ""),
            "condition_id": market.get("conditionId", ""),
            "question_id": market.get("questionId", ""),
            "oracle": market.get("oracleAddress", ""),
            "collateral_token": market.get("collateralToken", USDC_ADDRESS),
            "yes_token_id": yes_token_id,
            "no_token_id": no_token_id,
            "enable_neg_risk": market.get("negRisk", False) or market.get("event", {}).get("negRisk", False),
            "status": market.get("active", True) and not market.get("resolved", False) and "active" or "resolved",
            "created_at": market.get("creationTime", int(time.time()))
        }
    except Exception as e:
        print(f"[解析] 市场解析失败: {e}")
        return None

def verify_market(market_dict):
    """步骤 3：校验市场（按你文档要求）"""
    # 1. 校验 collateralToken 是否为 USDC
    if not Web3.is_address(market_dict["collateral_token"]):
        print(f"[校验] 无效 collateralToken: {market_dict['collateral_token']}")
        return False

    if market_dict["collateral_token"].lower() != USDC_ADDRESS.lower():
        print(f"[校验] 非 USDC 抵押品: {market_dict['collateral_token']}")
        return False

    # 2. 校验 conditionId 存在
    if not market_dict["condition_id"]:
        print(f"[校验] 缺少 conditionId")
        return False

    return True

def save_market_to_db(market_dict):
    """步骤 4：存储到数据库（upsert）"""
    try:
        upsert_market(conn, market_dict)
        print(f"[存储] 成功: {market_dict['slug']}")
        return True
    except Exception as e:
        print(f"[存储] 失败: {e}")
        return False

def run_market_discovery(event_slug=None):
    """任务 A 主入口：发现 + 解析 + 校验 + 存储"""
    print(f"\n=== 开始市场发现任务 | event_slug={event_slug} ===")
    markets = fetch_markets_from_api(event_slug)
    if not markets:
        print("无市场数据")
        return

    success = 0
    for m in markets:
        md = parse_single_market(m)
        if not md:
            continue
        if not verify_market(md):
            continue
        if save_market_to_db(md):
            success += 1

    print(f"=== 市场发现完成 | 成功: {success}/{len(markets)} ===")
    return success

def run_periodic_discovery(interval_hours=1, event_slug=None):
    """步骤 5：定期运行（每小时一次）"""
    print(f"启动定期市场发现 | 间隔: {interval_hours}h | event_slug={event_slug}")
    while True:
        run_market_discovery(event_slug)
        print(f"\n等待 {interval_hours} 小时后下次运行...\n")
        time.sleep(interval_hours * 3600)

# ======================
# 主函数入口
# ======================
if __name__ == "__main__":
    # 示例 1：一次性拉取指定 event_slug（你截图里的示例）
    run_market_discovery(event_slug="will-there-be-another-us-government-shutdown-by-january-31")

    # 示例 2：一次性全量拉取所有市场
    # run_market_discovery()

    # 示例 3：后台每小时自动拉取
    # run_periodic_discovery(interval_hours=1)