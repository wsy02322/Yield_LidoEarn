#!/usr/bin/env python3
"""
Independent EarnETH APY audit (do not trust Lido UI numbers).

Method:
  - Read Mellow Oracle getReport(asset).priceD18 at historical blocks (archive eth_call)
  - priceD18 = shares / assets (Mellow convention)
  - Net APY (holder, post-fee) = (price_start / price_end) ** (SECONDS_PER_YEAR / dt) - 1
  - Fees (protocol 1%, performance 10%) are minted as shares on oracle reports,
    so observed price path is already net of ongoing fees.
  - Dual bases:
      ETH:  assets/share from ETH/WETH report
      stETH: assets/share from wstETH report * stEthPerToken()
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from web3 import Web3

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RESULTS_DIR = ROOT / "results"
DATA_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

# Canonical Lido EarnETH deployments (docs.lido.fi)
VAULT = Web3.to_checksum_address("0x6a37725ca7f4CE81c004c955f7280d5C704a249e")
ORACLE = Web3.to_checksum_address("0xAda1f4c24603aB2fe5aBd35BCD12370e98A20358")
FEE_MANAGER = Web3.to_checksum_address("0xed4Fac879eE86F3aB0101993A3713e7cAA0488E1")
SHARE_MANAGER = Web3.to_checksum_address("0xBBFC8683C8fE8cF73777feDE7ab9574935fea0A4")
WSTETH = Web3.to_checksum_address("0x7f39C581F595B53c5cb19bD0b3f8dA6c935E2Ca0")
STETH = Web3.to_checksum_address("0xae7ab96520DE3A18E5e111B5EaAb095312D7fE84")
WETH = Web3.to_checksum_address("0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2")
NATIVE_ETH = Web3.to_checksum_address("0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE")

WINDOWS_DAYS = [1, 7, 14, 30, 90, 120, 180]
SECONDS_PER_YEAR = 365 * 24 * 3600
AVG_BLOCK_TIME = 12.0

RPC_CANDIDATES = [
    os.environ.get("ETH_RPC_URL", "").strip(),
    "https://eth.drpc.org",
    "https://gateway.tenderly.co/public/mainnet",
    "https://mainnet.gateway.tenderly.co",
    "https://rpc.mevblocker.io",
]
RPC_CANDIDATES = [r for r in RPC_CANDIDATES if r]

ORACLE_ABI = [
    {
        "inputs": [{"name": "asset", "type": "address"}],
        "name": "getReport",
        "outputs": [
            {
                "components": [
                    {"name": "priceD18", "type": "uint224"},
                    {"name": "timestamp", "type": "uint32"},
                    {"name": "isSuspicious", "type": "bool"},
                ],
                "name": "",
                "type": "tuple",
            }
        ],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "supportedAssets",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"name": "index", "type": "uint256"}],
        "name": "supportedAssetAt",
        "outputs": [{"name": "", "type": "address"}],
        "stateMutability": "view",
        "type": "function",
    },
]

FEE_ABI = [
    {"inputs": [], "name": "protocolFeeD6", "outputs": [{"name": "", "type": "uint24"}], "stateMutability": "view", "type": "function"},
    {"inputs": [], "name": "performanceFeeD6", "outputs": [{"name": "", "type": "uint24"}], "stateMutability": "view", "type": "function"},
    {"inputs": [], "name": "depositFeeD6", "outputs": [{"name": "", "type": "uint24"}], "stateMutability": "view", "type": "function"},
    {"inputs": [], "name": "redeemFeeD6", "outputs": [{"name": "", "type": "uint24"}], "stateMutability": "view", "type": "function"},
    {
        "inputs": [{"name": "vault", "type": "address"}],
        "name": "baseAsset",
        "outputs": [{"name": "", "type": "address"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"name": "vault", "type": "address"}],
        "name": "minPriceD18",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [{"name": "vault", "type": "address"}],
        "name": "timestamps",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {"inputs": [], "name": "feeRecipient", "outputs": [{"name": "", "type": "address"}], "stateMutability": "view", "type": "function"},
]

WSTETH_ABI = [
    {"inputs": [], "name": "stEthPerToken", "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view", "type": "function"},
]

SHARE_ABI = [
    {"inputs": [], "name": "totalSupply", "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "view", "type": "function"},
    {"inputs": [], "name": "symbol", "outputs": [{"name": "", "type": "string"}], "stateMutability": "view", "type": "function"},
]


@dataclass
class Snapshot:
    block: int
    block_time: int
    eth_price_d18: int
    eth_report_ts: int
    eth_suspicious: bool
    wsteth_price_d18: int
    wsteth_report_ts: int
    wsteth_suspicious: bool
    steth_per_wsteth: int
    eth_assets_per_share: float
    steth_assets_per_share: float
    wsteth_assets_per_share: float


def connect() -> Web3:
    errors: list[str] = []
    for rpc in RPC_CANDIDATES:
        try:
            w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 60}))
            if not w3.is_connected():
                errors.append(f"{rpc}: not connected")
                continue
            # archive probe (~2d old)
            latest = w3.eth.block_number
            probe = latest - int(2 * 86400 / AVG_BLOCK_TIME)
            oracle = w3.eth.contract(ORACLE, abi=ORACLE_ABI)
            oracle.functions.getReport(NATIVE_ETH).call(block_identifier=probe)
            print(f"[rpc] using {rpc} latest={latest}", file=sys.stderr)
            return w3
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{rpc}: {exc}")
    raise RuntimeError("No usable archive RPC.\n" + "\n".join(errors))


def ts_iso(ts: int) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def assets_per_share_from_price(price_d18: int) -> float:
    if price_d18 <= 0:
        raise ValueError("invalid price")
    # price = shares/assets => assets/share = 1e18 / price_d18  (both 1e18-scaled => ratio)
    return 1e18 / float(price_d18)


def net_apy(price_start: float, price_end: float, dt_seconds: float) -> float | None:
    """Mellow docs formula using inverted price; equivalent via assets/share growth."""
    if dt_seconds <= 0 or price_start <= 0 or price_end <= 0:
        return None
    return (price_start / price_end) ** (SECONDS_PER_YEAR / dt_seconds) - 1.0


def apy_from_assets(a0: float, a1: float, dt_seconds: float) -> float | None:
    if dt_seconds <= 0 or a0 <= 0 or a1 <= 0:
        return None
    return (a1 / a0) ** (SECONDS_PER_YEAR / dt_seconds) - 1.0


def estimate_gross_apy(net: float | None, protocol_fee: float, performance_fee: float) -> float | None:
    """
    Reverse-approximate holder net APY to pre-fee gross APY.

    Model (transparent, approximate):
      - protocol fee accrues ~ continuously as share inflation ≈ protocol_fee (annual)
      - performance fee takes `performance_fee` of positive excess return above 0
        after protocol drag on the inverted-price path.

      net ≈ (gross - protocol_fee) * (1 - performance_fee)   for gross > protocol_fee
      else net ≈ gross - protocol_fee                         (no perf fee if no gain)

    This is an estimate for audit context; net APY from oracle is authoritative.
    """
    if net is None:
        return None
    # Invert: if net + protocol suggests positive performance base
    # net = (g - m) * (1 - p)  =>  g = net / (1-p) + m
    # Only apply performance gross-up when net + m > 0
    if net + protocol_fee > 0 and performance_fee < 1:
        return net / (1.0 - performance_fee) + protocol_fee
    return net + protocol_fee


def has_valid_report(oracle, block: int) -> bool:
    try:
        rep = oracle.functions.getReport(NATIVE_ETH).call(block_identifier=block)
        return int(rep[0]) > 0 and int(rep[1]) > 0
    except Exception:  # noqa: BLE001
        return False


def find_first_report_block(w3: Web3, oracle) -> int:
    latest = w3.eth.block_number
    lo = max(1, latest - int(220 * 86400 / AVG_BLOCK_TIME))
    hi = latest
    if not has_valid_report(oracle, hi):
        raise RuntimeError("no current ETH oracle report")
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if has_valid_report(oracle, mid):
            hi = mid
        else:
            lo = mid
    return hi


def find_block_at_or_before(w3: Web3, target_ts: int, tip: int) -> int:
    """Binary search block with timestamp <= target_ts."""
    lo = max(1, tip - int((w3.eth.get_block(tip)["timestamp"] - target_ts) / AVG_BLOCK_TIME) - 5000)
    hi = tip
    # widen lo if needed
    while lo > 1 and w3.eth.get_block(lo)["timestamp"] > target_ts:
        lo = max(1, lo - 20000)
    if w3.eth.get_block(lo)["timestamp"] > target_ts:
        return lo
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if w3.eth.get_block(mid)["timestamp"] <= target_ts:
            lo = mid
        else:
            hi = mid
    return lo


def find_block_for_report_ts(w3: Web3, oracle, target_report_ts: int, tip: int, first_blk: int) -> int:
    """
    Latest block whose ETH oracle report timestamp is <= target_report_ts.
    """
    lo = first_blk
    hi = tip
    rep0 = oracle.functions.getReport(NATIVE_ETH).call(block_identifier=lo)
    if int(rep0[1]) > target_report_ts:
        return first_blk

    while lo + 1 < hi:
        mid = (lo + hi) // 2
        try:
            rep = oracle.functions.getReport(NATIVE_ETH).call(block_identifier=mid)
            rts = int(rep[1])
        except Exception:  # noqa: BLE001
            hi = mid
            continue
        if rts <= target_report_ts:
            lo = mid
        else:
            hi = mid
    return lo


def find_settlement_block(w3: Web3, oracle, report_ts: int, tip: int, first_blk: int) -> int:
    """
    First block at which ETH oracle report timestamp == report_ts.
    Sampling here keeps ETH and wstETH*stEthPerToken consistent (pre-rebase drift).
    """
    # Upper bound: last block still carrying this report
    upper = find_block_for_report_ts(w3, oracle, report_ts, tip, first_blk)
    lo = first_blk
    hi = upper
    # Ensure lo has older/equal
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        try:
            rts = int(oracle.functions.getReport(NATIVE_ETH).call(block_identifier=mid)[1])
        except Exception:  # noqa: BLE001
            hi = mid
            continue
        if rts < report_ts:
            lo = mid
        else:
            hi = mid
    # hi should be first with rts >= report_ts; verify
    rts_hi = int(oracle.functions.getReport(NATIVE_ETH).call(block_identifier=hi)[1])
    if rts_hi != report_ts:
        # fallback to upper (still on this report)
        return upper
    return hi


def take_snapshot(w3: Web3, oracle, wst, block: int) -> Snapshot:
    b = w3.eth.get_block(block)
    eth = oracle.functions.getReport(NATIVE_ETH).call(block_identifier=block)
    wst_rep = oracle.functions.getReport(WSTETH).call(block_identifier=block)
    rate = int(wst.functions.stEthPerToken().call(block_identifier=block))
    eth_price = int(eth[0])
    wst_price = int(wst_rep[0])
    eth_aps = assets_per_share_from_price(eth_price)
    wst_aps = assets_per_share_from_price(wst_price)
    steth_aps = wst_aps * (rate / 1e18)
    return Snapshot(
        block=block,
        block_time=int(b["timestamp"]),
        eth_price_d18=eth_price,
        eth_report_ts=int(eth[1]),
        eth_suspicious=bool(eth[2]),
        wsteth_price_d18=wst_price,
        wsteth_report_ts=int(wst_rep[1]),
        wsteth_suspicious=bool(wst_rep[2]),
        steth_per_wsteth=rate,
        eth_assets_per_share=eth_aps,
        steth_assets_per_share=steth_aps,
        wsteth_assets_per_share=wst_aps,
    )


def pct(x: float | None, digits: int = 4) -> str:
    if x is None:
        return "n/a"
    return f"{x * 100:.{digits}f}%"


def main() -> int:
    w3 = connect()
    oracle = w3.eth.contract(ORACLE, abi=ORACLE_ABI)
    fee = w3.eth.contract(FEE_MANAGER, abi=FEE_ABI)
    wst = w3.eth.contract(WSTETH, abi=WSTETH_ABI)
    share = w3.eth.contract(SHARE_MANAGER, abi=SHARE_ABI)

    tip = w3.eth.block_number
    tip_block = w3.eth.get_block(tip)
    tip_ts = int(tip_block["timestamp"])

    protocol_d6 = int(fee.functions.protocolFeeD6().call())
    performance_d6 = int(fee.functions.performanceFeeD6().call())
    deposit_d6 = int(fee.functions.depositFeeD6().call())
    redeem_d6 = int(fee.functions.redeemFeeD6().call())
    base_asset = fee.functions.baseAsset(VAULT).call()
    min_price = int(fee.functions.minPriceD18(VAULT).call())
    fee_ts = int(fee.functions.timestamps(VAULT).call())
    fee_recipient = fee.functions.feeRecipient().call()
    supply = int(share.functions.totalSupply().call())

    protocol_fee = protocol_d6 / 1e6
    performance_fee = performance_d6 / 1e6

    first_blk = find_first_report_block(w3, oracle)
    first_snap = take_snapshot(w3, oracle, wst, first_blk)
    end_snap = take_snapshot(w3, oracle, wst, tip)

    meta = {
        "generated_at": ts_iso(int(time.time())),
        "methodology": {
            "price_convention": "Mellow oracle priceD18 = shares/assets",
            "net_apy_formula": "(price_start/price_end)^(SECONDS_PER_YEAR/dt)-1",
            "eth_base": "assets/share from oracle.getReport(ETH)",
            "steth_base": "assets/share from oracle.getReport(wstETH) * wstETH.stEthPerToken()",
            "fees_note": (
                "Protocol + performance fees mint vault shares on oracle reports; "
                "observed price path is holder net. Deposit/redeem fees are separate "
                "entry/exit costs and are not in holding-period APY."
            ),
            "gross_apy_note": (
                "Gross APY is a reverse estimate: net/(1-perf)+protocol when net+protocol>0; "
                "net from oracle remains the primary audited figure."
            ),
            "source": "archive eth_call only; Lido website APY not used",
            "window_alignment": (
                "Windows are anchored to end oracle report timestamp; start uses the oracle "
                "report at/before end_report_ts - window_days, sampled at that report's "
                "settlement block (first block carrying the report) to avoid mid-cycle "
                "stEthPerToken drift between ETH and stETH bases."
            ),
        },
        "contracts": {
            "vault": VAULT,
            "oracle": ORACLE,
            "fee_manager": FEE_MANAGER,
            "share_manager": SHARE_MANAGER,
            "wsteth": WSTETH,
            "steth": STETH,
        },
        "fees_onchain": {
            "protocol_fee_d6": protocol_d6,
            "protocol_fee": protocol_fee,
            "performance_fee_d6": performance_d6,
            "performance_fee": performance_fee,
            "deposit_fee_d6": deposit_d6,
            "redeem_fee_d6": redeem_d6,
            "base_asset": base_asset,
            "min_price_d18": min_price,
            "fee_state_timestamp": fee_ts,
            "fee_recipient": fee_recipient,
        },
        "vault_state": {
            "tip_block": tip,
            "tip_time": ts_iso(tip_ts),
            "earnETH_total_supply": supply / 1e18,
            "first_report_block": first_blk,
            "first_report_time": ts_iso(first_snap.eth_report_ts),
            "current_eth_assets_per_share": end_snap.eth_assets_per_share,
            "current_steth_assets_per_share": end_snap.steth_assets_per_share,
            "current_wsteth_assets_per_share": end_snap.wsteth_assets_per_share,
            "history_span_days": (end_snap.eth_report_ts - first_snap.eth_report_ts) / 86400,
        },
    }

    snapshots: dict[str, Any] = {
        "end": asdict(end_snap),
        "first": asdict(first_snap),
        "windows": {},
    }

    results_eth: list[dict[str, Any]] = []
    results_steth: list[dict[str, Any]] = []
    results_wsteth_strategy: list[dict[str, Any]] = []

    for days in WINDOWS_DAYS:
        target_report_ts = end_snap.eth_report_ts - days * 86400
        row_common = {"window_days": days}

        if target_report_ts < first_snap.eth_report_ts:
            note = (
                f"insufficient history: vault first report at {ts_iso(first_snap.eth_report_ts)}; "
                f"need report at/before {ts_iso(target_report_ts)}"
            )
            for bucket, base in (
                (results_eth, "ETH"),
                (results_steth, "stETH"),
                (results_wsteth_strategy, "wstETH_strategy"),
            ):
                bucket.append(
                    {
                        **row_common,
                        "base": base,
                        "available": False,
                        "note": note,
                        "net_apy": None,
                        "gross_apy_est": None,
                    }
                )
            snapshots["windows"][str(days)] = {"available": False, "note": note}
            continue

        # Pick the oracle report at/before target, then sample its settlement block
        carrier_blk = find_block_for_report_ts(w3, oracle, target_report_ts, tip, first_blk)
        carrier_rep = oracle.functions.getReport(NATIVE_ETH).call(block_identifier=carrier_blk)
        start_report_ts = int(carrier_rep[1])
        start_blk = find_settlement_block(w3, oracle, start_report_ts, tip, first_blk)
        start_snap = take_snapshot(w3, oracle, wst, start_blk)
        # End snapshot: settle on current report's first block for consistency
        end_settle_blk = find_settlement_block(w3, oracle, end_snap.eth_report_ts, tip, first_blk)
        end_settle = take_snapshot(w3, oracle, wst, end_settle_blk)
        report_lag_days = (target_report_ts - start_snap.eth_report_ts) / 86400
        snapshots["windows"][str(days)] = {
            "available": True,
            "target_report_ts": target_report_ts,
            "report_lag_days": report_lag_days,
            "start": asdict(start_snap),
            "end_settlement": asdict(end_settle),
        }

        # Prefer oracle report timestamps for dt (settlement clock)
        dt_eth = end_settle.eth_report_ts - start_snap.eth_report_ts
        dt_wst = end_settle.wsteth_report_ts - start_snap.wsteth_report_ts
        if dt_eth <= 0:
            dt_eth = end_settle.block_time - start_snap.block_time
        if dt_wst <= 0:
            dt_wst = end_settle.block_time - start_snap.block_time

        # Skip degenerate windows (same report)
        if dt_eth < 3600:
            note = f"insufficient report cadence for {days}d window (dt={dt_eth}s)"
            for bucket, base in (
                (results_eth, "ETH"),
                (results_steth, "stETH"),
                (results_wsteth_strategy, "wstETH_strategy"),
            ):
                bucket.append(
                    {
                        **row_common,
                        "base": base,
                        "available": False,
                        "note": note,
                        "net_apy": None,
                        "gross_apy_est": None,
                    }
                )
            snapshots["windows"][str(days)]["available"] = False
            snapshots["windows"][str(days)]["note"] = note
            continue

        eth_net = net_apy(float(start_snap.eth_price_d18), float(end_settle.eth_price_d18), float(dt_eth))
        eth_net_aps = apy_from_assets(start_snap.eth_assets_per_share, end_settle.eth_assets_per_share, float(dt_eth))
        steth_net = apy_from_assets(
            start_snap.steth_assets_per_share, end_settle.steth_assets_per_share, float(dt_wst)
        )
        wst_net = net_apy(float(start_snap.wsteth_price_d18), float(end_settle.wsteth_price_d18), float(dt_wst))
        stake_net = apy_from_assets(
            start_snap.steth_per_wsteth / 1e18, end_settle.steth_per_wsteth / 1e18, float(dt_wst)
        )

        results_eth.append(
            {
                **row_common,
                "base": "ETH",
                "available": True,
                "start_block": start_snap.block,
                "end_block": end_settle.block,
                "start_report_ts": start_snap.eth_report_ts,
                "end_report_ts": end_settle.eth_report_ts,
                "target_report_ts": target_report_ts,
                "report_lag_days": report_lag_days,
                "dt_seconds": dt_eth,
                "dt_days": dt_eth / 86400,
                "price_start_d18": start_snap.eth_price_d18,
                "price_end_d18": end_settle.eth_price_d18,
                "assets_per_share_start": start_snap.eth_assets_per_share,
                "assets_per_share_end": end_settle.eth_assets_per_share,
                "net_apy": eth_net,
                "net_apy_assets_check": eth_net_aps,
                "gross_apy_est": estimate_gross_apy(eth_net, protocol_fee, performance_fee),
                "period_simple_return": end_settle.eth_assets_per_share / start_snap.eth_assets_per_share - 1.0,
            }
        )
        results_steth.append(
            {
                **row_common,
                "base": "stETH",
                "available": True,
                "start_block": start_snap.block,
                "end_block": end_settle.block,
                "start_report_ts": start_snap.wsteth_report_ts,
                "end_report_ts": end_settle.wsteth_report_ts,
                "target_report_ts": target_report_ts,
                "report_lag_days": report_lag_days,
                "dt_seconds": dt_wst,
                "dt_days": dt_wst / 86400,
                "wsteth_price_start_d18": start_snap.wsteth_price_d18,
                "wsteth_price_end_d18": end_settle.wsteth_price_d18,
                "steth_per_wsteth_start": start_snap.steth_per_wsteth,
                "steth_per_wsteth_end": end_settle.steth_per_wsteth,
                "assets_per_share_start": start_snap.steth_assets_per_share,
                "assets_per_share_end": end_settle.steth_assets_per_share,
                "net_apy": steth_net,
                "gross_apy_est": estimate_gross_apy(steth_net, protocol_fee, performance_fee),
                "period_simple_return": end_settle.steth_assets_per_share / start_snap.steth_assets_per_share - 1.0,
                "implied_staking_apy_via_wsteth_rate": stake_net,
            }
        )
        results_wsteth_strategy.append(
            {
                **row_common,
                "base": "wstETH_strategy_alpha",
                "available": True,
                "note": (
                    "APY from wstETH oracle price only: growth in wstETH-per-share. "
                    "Approximates strategy yield on top of holding wstETH/stETH principal "
                    "(staking already embedded in wstETH exchange rate vs ETH)."
                ),
                "dt_seconds": dt_wst,
                "dt_days": dt_wst / 86400,
                "net_apy": wst_net,
                "gross_apy_est": estimate_gross_apy(wst_net, protocol_fee, performance_fee),
                "assets_per_share_start_wsteth": start_snap.wsteth_assets_per_share,
                "assets_per_share_end_wsteth": end_settle.wsteth_assets_per_share,
            }
        )

        print(
            f"[window {days:>3}d] ETH net={pct(eth_net)}  stETH net={pct(steth_net)}  "
            f"wstETH-alpha net={pct(wst_net)}  dt_eth={dt_eth/86400:.3f}d  lag={report_lag_days:.3f}d "
            f"peg_gap_start_bps={(start_snap.eth_assets_per_share/start_snap.steth_assets_per_share-1)*1e4:.3f} "
            f"peg_gap_end_bps={(end_settle.eth_assets_per_share/end_settle.steth_assets_per_share-1)*1e4:.3f}",
            file=sys.stderr,
        )

    out = {
        "meta": meta,
        "apy_eth_base": results_eth,
        "apy_steth_base": results_steth,
        "apy_wsteth_strategy_alpha": results_wsteth_strategy,
        "snapshots": snapshots,
    }

    raw_path = DATA_DIR / "snapshots.json"
    result_path = RESULTS_DIR / "apy_results.json"
    md_path = RESULTS_DIR / "APY_REPORT.md"

    raw_path.write_text(json.dumps(snapshots, indent=2))
    result_path.write_text(json.dumps(out, indent=2))

    # Markdown report
    lines = [
        "# Lido EarnETH Independent APY Audit",
        "",
        f"- Generated (UTC): `{meta['generated_at']}`",
        f"- Tip block: `{tip}` (`{ts_iso(tip_ts)}`)",
        f"- First oracle report: block `{first_blk}` (`{ts_iso(first_snap.eth_report_ts)}`)",
        f"- History span: **{meta['vault_state']['history_span_days']:.2f} days**",
        f"- earnETH supply: **{supply/1e18:.4f}**",
        "",
        "## Fees (on-chain FeeManager, not UI copy)",
        "",
        f"| Fee | D6 | Rate |",
        f"|---|---:|---:|",
        f"| Protocol (platform/management) | {protocol_d6} | {protocol_fee*100:.2f}% / year |",
        f"| Performance | {performance_d6} | {performance_fee*100:.2f}% of gains |",
        f"| Deposit | {deposit_d6} | {deposit_d6/1e4:.2f}% |",
        f"| Redeem | {redeem_d6} | {redeem_d6/1e4:.2f}% |",
        "",
        f"- Fee base asset: `{base_asset}`",
        f"- Fee recipient: `{fee_recipient}`",
        "",
        "**Net APY** is computed from oracle price path and is already after share-minted protocol/performance fees.",
        "**Gross APY (est.)** reverse-applies the fee model; treat as approximate.",
        "",
        "## ETH base (unit of account = ETH)",
        "",
        "| Window | Available | dt (days) | Assets/share start → end | Period return | Net APY | Gross APY est. |",
        "|---:|:---:|---:|---|---:|---:|---:|",
    ]
    for r in results_eth:
        if not r["available"]:
            lines.append(f"| {r['window_days']}d | no | | | | n/a | n/a |")
            continue
        lines.append(
            f"| {r['window_days']}d | yes | {r['dt_days']:.4f} | "
            f"{r['assets_per_share_start']:.8f} → {r['assets_per_share_end']:.8f} | "
            f"{pct(r['period_simple_return'])} | {pct(r['net_apy'])} | {pct(r['gross_apy_est'])} |"
        )

    lines += [
        "",
        "## stETH base (unit of account = stETH via wstETH·stEthPerToken)",
        "",
        "| Window | Available | dt (days) | Assets/share start → end | Period return | Net APY | Gross APY est. | Implied staking APY |",
        "|---:|:---:|---:|---|---:|---:|---:|---:|",
    ]
    for r in results_steth:
        if not r["available"]:
            lines.append(f"| {r['window_days']}d | no | | | | n/a | n/a | n/a |")
            continue
        lines.append(
            f"| {r['window_days']}d | yes | {r['dt_days']:.4f} | "
            f"{r['assets_per_share_start']:.8f} → {r['assets_per_share_end']:.8f} | "
            f"{pct(r['period_simple_return'])} | {pct(r['net_apy'])} | {pct(r['gross_apy_est'])} | "
            f"{pct(r.get('implied_staking_apy_via_wsteth_rate'))} |"
        )

    lines += [
        "",
        "## Supplemental: wstETH strategy alpha (not requested base, for audit context)",
        "",
        "Growth in **wstETH per share** only — approximates DeFi strategy yield versus holding wstETH/stETH.",
        "",
        "| Window | Net APY | Gross APY est. |",
        "|---:|---:|---:|",
    ]
    for r in results_wsteth_strategy:
        if not r["available"]:
            lines.append(f"| {r['window_days']}d | n/a | n/a |")
            continue
        lines.append(f"| {r['window_days']}d | {pct(r['net_apy'])} | {pct(r['gross_apy_est'])} |")

    lines += [
        "",
        "## Notes",
        "",
        "1. UI at stake.lido.fi was not used as a data source.",
        "2. ETH and stETH bases are nearly identical while stETH≈ETH peg holds; residual gaps come from report timing vs `stEthPerToken` updates.",
        "3. Window **180d** may be unavailable: vault oracle history starts 2026-02-02.",
        "4. Suspicious-report flags on endpoints were recorded in snapshots JSON.",
        "",
        f"Artifacts: `{result_path.relative_to(ROOT)}`, `{raw_path.relative_to(ROOT)}`",
    ]
    md_path.write_text("\n".join(lines) + "\n")

    print("\n=== ETH base Net APY ===")
    for r in results_eth:
        print(f"  {r['window_days']:>3}d  {pct(r.get('net_apy'))}" + ("" if r["available"] else "  (insufficient history)"))
    print("=== stETH base Net APY ===")
    for r in results_steth:
        print(f"  {r['window_days']:>3}d  {pct(r.get('net_apy'))}" + ("" if r["available"] else "  (insufficient history)"))
    print(f"\nWrote {result_path}")
    print(f"Wrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
