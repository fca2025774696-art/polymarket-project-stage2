from typing import List, Dict, Optional
import sqlite3

# ------------------------------
# 1. 保存市场信息（存在则更新，不存在则插入）
# ------------------------------
def upsert_market(conn: sqlite3.Connection, market_dict: Dict) -> None:
    """
    插入或更新市场信息
    :param conn: 数据库连接
    :param market_dict: 市场信息字典，包含所有 markets 表字段
    """
    cursor = conn.cursor()
    cursor.execute('''
    INSERT INTO markets (
        slug, condition_id, question_id, oracle, collateral_token,
        yes_token_id, no_token_id, enable_neg_risk, status, created_at
    ) VALUES (
        :slug, :condition_id, :question_id, :oracle, :collateral_token,
        :yes_token_id, :no_token_id, :enable_neg_risk, :status, :created_at
    ) ON CONFLICT(slug) DO UPDATE SET
        condition_id = :condition_id,
        question_id = :question_id,
        oracle = :oracle,
        collateral_token = :collateral_token,
        yes_token_id = :yes_token_id,
        no_token_id = :no_token_id,
        enable_neg_risk = :enable_neg_risk,
        status = :status,
        created_at = :created_at
    ''', market_dict)
    conn.commit()

# ------------------------------
# 2. 批量保存交易记录
# ------------------------------
def insert_trades(conn: sqlite3.Connection, trades_list: List[Dict]) -> None:
    """
    批量插入交易记录，利用唯一索引避免重复
    :param conn: 数据库连接
    :param trades_list: 交易记录字典列表
    """
    cursor = conn.cursor()
    cursor.executemany('''
    INSERT OR IGNORE INTO trades (
        market_id, tx_hash, log_index, maker, taker,
        side, outcome, price, size, timestamp
    ) VALUES (
        :market_id, :tx_hash, :log_index, :maker, :taker,
        :side, :outcome, :price, :size, :timestamp
    )
    ''', trades_list)
    conn.commit()

# ------------------------------
# 3. 根据 slug 查询市场信息
# ------------------------------
def fetch_market_by_slug(conn: sqlite3.Connection, slug: str) -> Optional[Dict]:
    """
    根据 slug 查询单个市场
    :param conn: 数据库连接
    :param slug: 市场唯一标识符
    :return: 市场信息字典，不存在返回 None
    """
    cursor = conn.cursor()
    cursor.execute('''
    SELECT * FROM markets WHERE slug = ?
    ''', (slug,))
    row = cursor.fetchone()
    if row:
        columns = [desc[0] for desc in cursor.description]
        return dict(zip(columns, row))
    return None

# ------------------------------
# 4. 根据市场 ID 查询交易记录
# ------------------------------
def fetch_trades_for_market(
    conn: sqlite3.Connection,
    market_id: int,
    limit: int = 100,
    offset: int = 0
) -> List[Dict]:
    """
    分页查询指定市场的交易记录
    :param conn: 数据库连接
    :param market_id: 市场 ID
    :param limit: 每页数量
    :param offset: 偏移量
    :return: 交易记录字典列表
    """
    cursor = conn.cursor()
    cursor.execute('''
    SELECT * FROM trades 
    WHERE market_id = ? 
    ORDER BY timestamp DESC 
    LIMIT ? OFFSET ?
    ''', (market_id, limit, offset))
    rows = cursor.fetchall()
    columns = [desc[0] for desc in cursor.description]
    return [dict(zip(columns, row)) for row in rows]

# ------------------------------
# 5. 辅助函数：更新同步状态（常用，建议加上）
# ------------------------------
def update_sync_state(conn: sqlite3.Connection, key: str, last_block: int) -> None:
    """更新同步进度"""
    cursor = conn.cursor()
    cursor.execute('''
    UPDATE sync_state 
    SET last_block = ?, updated_at = CURRENT_TIMESTAMP 
    WHERE key = ?
    ''', (last_block, key))
    conn.commit()

# ------------------------------
# 6. 辅助函数：获取同步状态
# ------------------------------
def get_sync_state(conn: sqlite3.Connection, key: str) -> Optional[Dict]:
    """获取当前同步高度"""
    cursor = conn.cursor()
    cursor.execute('''
    SELECT * FROM sync_state WHERE key = ?
    ''', (key,))
    row = cursor.fetchone()
    if row:
        columns = [desc[0] for desc in cursor.description]
        return dict(zip(columns, row))
    return None