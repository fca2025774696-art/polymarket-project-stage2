import sqlite3
import os
from typing import Optional


def init_db(db_path: str = "./data/indexer.db") -> sqlite3.Connection:
    """
    初始化数据库，创建所有表结构
    :param db_path: 数据库文件路径
    :return: sqlite 连接
    """
    # 确保目录存在
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # ======================
    # 1. markets 表（市场信息）
    # ======================
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS markets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        slug VARCHAR(255) NOT NULL,
        condition_id VARCHAR(255) NOT NULL,
        question_id VARCHAR(255) NOT NULL,
        oracle VARCHAR(255) NOT NULL,
        collateral_token VARCHAR(255) NOT NULL,
        yes_token_id VARCHAR(255) NOT NULL,
        no_token_id VARCHAR(255) NOT NULL,
        enable_neg_risk BOOLEAN DEFAULT 0,
        status VARCHAR(50) DEFAULT 'active',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(slug),
        UNIQUE(condition_id)
    )
    ''')

    # ======================
    # 2. trades 表（交易记录）
    # ======================
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        market_id INTEGER NOT NULL,
        tx_hash VARCHAR(255) NOT NULL,
        log_index INTEGER NOT NULL,
        maker VARCHAR(255) NOT NULL,
        taker VARCHAR(255) NOT NULL,
        side VARCHAR(10) NOT NULL,  -- BUY / SELL
        outcome VARCHAR(10) NOT NULL, -- YES / NO
        price DECIMAL(20, 10) NOT NULL,
        size DECIMAL(20, 10) NOT NULL,
        timestamp TIMESTAMP NOT NULL,
        FOREIGN KEY (market_id) REFERENCES markets(id),
        UNIQUE(tx_hash, log_index)  -- 唯一索引，防止重复插入
    )
    ''')

    # ======================
    # 3. events 表（事件信息）
    # ======================
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_type VARCHAR(50) NOT NULL,
        market_id INTEGER NOT NULL,
        tx_hash VARCHAR(255) NOT NULL,
        log_index INTEGER NOT NULL,
        data TEXT NOT NULL,  -- 事件详情 JSON
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (market_id) REFERENCES markets(id),
        UNIQUE(tx_hash, log_index)
    )
    ''')

    # ======================
    # 4. sync_state 表（同步状态）
    # ======================
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS sync_state (
        key VARCHAR(50) PRIMARY KEY,
        last_block INTEGER NOT NULL DEFAULT 0,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    ''')

    # 初始化默认同步状态
    cursor.execute('''
    INSERT OR IGNORE INTO sync_state (key, last_block)
    VALUES 
        ('market_sync', 0),
        ('trade_sync', 0),
        ('global_indexer', 0)
    ''')

    conn.commit()
    return conn


def get_db_connection(db_path: str = "./data/indexer.db") -> sqlite3.Connection:
    """获取数据库连接（复用）"""
    return sqlite3.connect(db_path)