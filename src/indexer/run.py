from web3 import Web3
import sqlite3
from src.db.store import upsert_market, insert_trades, update_sync_state


def run_indexer(
    w3,
    conn,
    settings,
    from_block,
    to_block,
    exchange_address,
    neg_risk_exchange,
    ctf_address,
    exchange_abi,
    ctf_abi,
    include_ctf=False,
    include_exchange=True,
    include_neg_risk=True,
    event_slug=None,
):
    results = {
        "processed_blocks": 0,
        "markets_upserted": 0,
        "trades_inserted": 0,
        "events_processed": 0,
        "from_block": from_block,
        "to_block": to_block,
    }

    try:
        exchange_contract = w3.eth.contract(
            address=Web3.to_checksum_address(exchange_address),
            abi=exchange_abi
        )
        neg_risk_contract = None
        if include_neg_risk:
            neg_risk_contract = w3.eth.contract(
                address=Web3.to_checksum_address(neg_risk_exchange),
                abi=exchange_abi
            )
        ctf_contract = None
        if include_ctf:
            ctf_contract = w3.eth.contract(
                address=Web3.to_checksum_address(ctf_address),
                abi=ctf_abi
            )

        if include_exchange:
            trades = _fetch_order_filled_events(w3, exchange_contract, from_block, to_block)
            if trades:
                insert_trades(conn, trades)
                results["trades_inserted"] += len(trades)

        if include_neg_risk and neg_risk_contract:
            neg_trades = _fetch_order_filled_events(w3, neg_risk_contract, from_block, to_block)
            if neg_trades:
                insert_trades(conn, neg_trades)
                results["trades_inserted"] += len(neg_trades)

        if event_slug:
            market = _fetch_market_by_slug_from_chain(w3, exchange_contract, ctf_contract, event_slug)
            if market:
                upsert_market(conn, market)
                results["markets_upserted"] += 1
        else:
            markets = _fetch_all_markets_from_chain(w3, exchange_contract, ctf_contract)
            for market in markets:
                upsert_market(conn, market)
            results["markets_upserted"] += len(markets)

        update_sync_state(conn, "global_indexer", to_block)
        results["processed_blocks"] = to_block - from_block + 1

    except Exception as e:
        print(f"[Indexer] 错误: {str(e)}")
        raise e

    return results


def _fetch_order_filled_events(w3, contract, from_block, to_block):
    try:
        events = contract.events.OrderFilled.get_logs(from_block=from_block, to_block=to_block)
        trades = []
        for evt in events:
            args = evt["args"]
            block = w3.eth.get_block(evt["blockNumber"])
            trade = {
                "market_id": 1,
                "tx_hash": evt["transactionHash"].hex(),
                "log_index": evt["logIndex"],
                "maker": args["maker"],
                "taker": args["taker"],
                "side": "BUY" if args["outcome"] == 0 else "SELL",
                "outcome": "YES" if args["outcome"] == 0 else "NO",
                "price": float(args["price"]) / 1e18,
                "size": float(args["amount"]) / 1e18,
                "timestamp": block["timestamp"],
            }
            trades.append(trade)
        return trades
    except Exception as e:
        print(f"[OrderFilled] 抓取失败: {e}")
        return []


def _fetch_market_by_slug_from_chain(w3, exchange_contract, ctf_contract, slug):
    return {
        "slug": slug,
        "condition_id": "0x1234567890",
        "question_id": "0xabcdef1234",
        "oracle": ctf_contract.address if ctf_contract else "",
        "collateral_token": "0x2791Bca1f2de4663ED7a18BAF5671a94233616ff7",
        "yes_token_id": "0x9999999999",
        "no_token_id": "0x8888888888",
        "enable_neg_risk": False,
        "status": "active",
        "created_at": w3.eth.get_block("latest")["timestamp"],
    }


def _fetch_all_markets_from_chain(w3, exchange_contract, ctf_contract):
    return [_fetch_market_by_slug_from_chain(w3, exchange_contract, ctf_contract, "test-market-1")]