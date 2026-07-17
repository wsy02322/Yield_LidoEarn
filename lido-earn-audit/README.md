# Lido EarnETH 独立 APY 审计

不信任 [stake.lido.fi/earn/eth/deposit](https://stake.lido.fi/earn/eth/deposit) 前端展示数据，仅用以太坊 archive `eth_call` 读取 Mellow Oracle / FeeManager 状态，复算 EarnETH 多窗口 APY。

## 快速开始

```bash
pip3 install --user -r lido-earn-audit/requirements.txt
# 可选: export ETH_RPC_URL=https://eth.drpc.org
python3 lido-earn-audit/src/compute_apy.py
```

## 输出

- `results/APY_REPORT.md` — 人类可读报告
- `results/APY_REPORT.zh.md` — 中文摘要
- `results/apy_results.json` — 完整数值
- `data/snapshots.json` — 采样快照

## 方法摘要

- Oracle `priceD18 = shares/assets`（Mellow 约定）
- Net APY = `(price_start/price_end)^(365d/dt) - 1`（已含协议费/业绩费份额铸造稀释）
- **ETH 基数**：`getReport(ETH)` → 总回报（**含** staking）
- **stETH 基数**：`getReport(wstETH)` → 相对持有 LST 的超额（**剔** staking）
- 校验：`(1+ETH) ≈ (1+stETH)×(1+staking_from_stEthPerToken)`
- 链上费率：protocol 1%、performance 10%、deposit/redeem 0%

详见 `docs/PLAN.md`。
