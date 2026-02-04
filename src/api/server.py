from flask import Flask, request, jsonify
import sqlite3
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))
from src.db.store import (
    fetch_market_by_slug,
    fetch_trades_for_market,
    get_sync_state
)
from src.db.schema import get_db_connection

app = Flask(__name__)
conn = get_db_connection()

# 1. GET /events/{slug} → 获取事件详情
@app.route("/events/<slug>", methods=["GET"])
def get_event(slug):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM events WHERE slug = ?", (slug,))
    row = cursor.fetchone()
    if not row:
        return jsonify({"error": "事件不存在"}), 404
    columns = [d[0] for d in cursor.description]
    return jsonify(dict(zip(columns, row)))

# 2. GET /events/{slug}/markets → 获取事件下所有市场
@app.route("/events/<slug>/markets", methods=["GET"])
def get_event_markets(slug):
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM markets WHERE slug LIKE ?", (f"{slug}%",))
    rows = cursor.fetchall()
    columns = [d[0] for d in cursor.description]
    return jsonify([dict(zip(columns, r)) for r in rows])

# 3. GET /markets/{slug} → 获取市场详情
@app.route("/markets/<slug>", methods=["GET"])
def get_market(slug):
    market = fetch_market_by_slug(conn, slug)
    if not market:
        return jsonify({"error": "市场不存在"}), 404
    return jsonify(market)

# 4. GET /markets/{slug}/trades → 获取市场交易记录（支持分页、区块过滤）
@app.route("/markets/<slug>/trades", methods=["GET"])
def get_market_trades(slug):
    limit = int(request.args.get("limit", 100))
    cursor = int(request.args.get("cursor", 0))
    from_block = request.args.get("fromBlock")
    to_block = request.args.get("toBlock")

    market = fetch_market_by_slug(conn, slug)
    if not market:
        return jsonify({"error": "市场不存在"}), 404

    trades = fetch_trades_for_market(conn, market["id"], limit, cursor)
    if from_block and to_block:
        trades = [t for t in trades if from_block <= t["block_number"] <= to_block]
    return jsonify(trades)

# 5. GET /tokens/{token_id}/trades → 按 TokenId 获取交易记录
@app.route("/tokens/<token_id>/trades", methods=["GET"])
def get_token_trades(token_id):
    limit = int(request.args.get("limit", 100))
    cursor = int(request.args.get("cursor", 0))
    from_block = request.args.get("fromBlock")
    to_block = request.args.get("toBlock")

    c = conn.cursor()
    query = """
        SELECT t.* FROM trades t
        JOIN markets m ON t.market_id = m.id
        WHERE m.yes_token_id = ? OR m.no_token_id = ?
        LIMIT ? OFFSET ?
    """
    c.execute(query, (token_id, token_id, limit, cursor))
    rows = c.fetchall()
    columns = [d[0] for d in c.description]
    trades = [dict(zip(columns, r)) for r in rows]

    if from_block and to_block:
        trades = [t for t in trades if from_block <= t["block_number"] <= to_block]
    return jsonify(trades)

# 健康检查
@app.route("/health", methods=["GET"])
def health():
    sync = get_sync_state(conn, "global_indexer")
    return jsonify({
        "status": "ok",
        "sync_block": sync["last_block"] if sync else 0
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)