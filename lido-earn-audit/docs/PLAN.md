# Lido EarnETH 独立 APY 审计计划

## 目标
不信任 stake.lido.fi 前端展示数据，基于链上可验证状态独立计算 EarnETH 在
时间窗口 `[1, 7, 14, 30, 90, 120, 180]` 天的 APY。
分别以 **stETH** 与 **ETH** 为计价基数输出两套结果，并明确 fees 影响。

## 合约锚点（Lido Docs）
- Vault: `0x6a37725ca7f4CE81c004c955f7280d5C704a249e`
- Oracle: `0xAda1f4c24603aB2fe5aBd35BCD12370e98A20358`
- ShareManager (earnETH): `0xBBFC8683C8fE8cF73777feDE7ab9574935fea0A4`
- FeeManager: `0xed4Fac879eE86F3aB0101993A3713e7cAA0488E1`
- 标称费率：Platform/Protocol fee 1%，Performance fee 10%

## 方法论

### 1. 份额定价（Mellow Core Vaults）
Oracle `priceD18` 定义为 **shares / assets**（非 ERC4626 常规 assets/shares）。
资产增值 → price 下降。官方（Mellow stRATEGY docs）APY：

```
APY = (price_start / price_end) ^ (seconds_per_year / dt) - 1
```

该 price 路径已在每次 Oracle report 时 mint fee shares，因此 **持有人观测到的 APY 为费后净值（net）**。

### 2. Fees 处理
- Protocol fee（management，1%）：按时间 mint shares 稀释持有人
- Performance fee（10%）：price 相对 minPrice 改善时 mint shares
- Deposit/Redeem fee：进出场一次性，不进入持仓期 APY（报告中单独标注）
- 审计输出：
  - **Net APY**：直接用 oracle price / assets-per-share（费后，持有人实际）
  - **Gross APY（近似）**：在 net 基础上按已知费率反推（protocol 近似加回 1%，performance 需用 FeeManager 状态；以链上读取的实际 D6 费率为准）

### 3. 双基数
假设 vault 记账底层为 wstETH（以链上 `FeeManager.baseAsset` / redeem 资产为准）：
- **stETH 基数**：`assets_per_share_stETH = assets_wstETH_per_share * stETH.getPooledEthByShares(1e18)`
  - 含 staking rebase + 策略收益
  - 相对“裸持 stETH”的超额 ≈ 策略 alpha（另算 excess）
- **ETH 基数**：`assets_per_share_ETH = assets_per_share_stETH * (stETH≈ETH 用 Chainlink 或 stETH/ETH 池价；若 stETH 与 ETH 1:1 记账则直接用 stETH 值并注明假设)`
  - 或：`wstETH_per_share * wstETH.getStETHByWstETH * eth_per_steth`

### 4. 数据采样
对每个窗口终点（最新可信 report）与起点（T-N 天）取 archive `eth_call`：
- `oracle.getReport(baseAsset)` → priceD18, timestamp
- `stETH.getPooledEthByShares(1e18)` / `wstETH.stEthPerToken()`
- `FeeManager` 费率与 `minPriceD18`
优先对齐 Oracle report timestamp，而非墙钟整天边界，避免跨 report 插值误差。

### 5. 输出
表格 + JSON：各窗口 net/gross APY（stETH、ETH），样本量、起止 price、fees、数据缺口说明。
