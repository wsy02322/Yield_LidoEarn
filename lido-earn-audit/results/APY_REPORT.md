# Lido EarnETH Independent APY Audit

- Generated (UTC): `2026-07-17T11:05:37Z`
- Tip block: `25551993` (`2026-07-17T11:05:23Z`)
- First oracle report: block `24370550` (`2026-02-02T17:04:47Z`)
- History span: **164.68 days**
- earnETH supply: **79666.5300**

## Base definitions (important)

| Base | What it measures | Includes staking? |
|---|---|---|
| **ETH** | ETH value per earnETH share (`getReport(ETH)`) | **Yes** (total return) |
| **stETH** | wstETH per earnETH share (`getReport(wstETH)`) | **No** (excess vs holding LST) |

Decomposition: `(1 + ETH_APY) ≈ (1 + stETH_APY) × (1 + staking_APY) - 1`.

## Fees (on-chain FeeManager)

| Fee | D6 | Rate |
|---|---:|---:|
| Protocol | 10000 | 1.00% / year |
| Performance | 100000 | 10.00% of gains |
| Deposit | 0 | 0.00% |
| Redeem | 0 | 0.00% |

- Fee base asset: `0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE`
- Fee recipient: `0xcCf2daba8Bb04a232a2fDA0D01010D4EF6C69B85`

## ETH base (total return in ETH)

| Window | dt | ETH/share | Period | Net APY | Gross est. | staking | stETH-base | recomposed |
|---:|---:|---|---:|---:|---:|---:|---:|---:|
| 1d | 1.9558 | 1.01191169 → 1.01197632 | 0.0064% | 1.1992% | 2.3324% | 2.2769% | -1.0538% | 1.1992% |
| 7d | 7.1490 | 1.01138893 → 1.01197632 | 0.0581% | 3.0087% | 4.3430% | 2.1802% | 0.8108% | 3.0087% |
| 14d | 14.0825 | 1.01062800 → 1.01197632 | 0.1334% | 3.5160% | 4.9067% | 2.2344% | 1.2536% | 3.5160% |
| 30d | 30.0610 | 1.00891409 → 1.01197632 | 0.3035% | 3.7483% | 5.1647% | 2.3078% | 1.4080% | 3.7483% |
| 90d | 90.8089 | 1.00542667 → 1.01197632 | 0.6514% | 2.6442% | 3.9380% | 2.4339% | 0.2054% | 2.6442% |
| 120d | 120.8435 | 1.00195512 → 1.01197632 | 1.0002% | 3.0516% | 4.3906% | 2.4391% | 0.5978% | 3.0516% |
| 180d | | | | n/a | n/a | | | |

## stETH base (excess vs holding LST — excludes staking)

| Window | dt | wstETH/share | Period | Net APY | Gross est. | staking excluded |
|---:|---:|---|---:|---:|---:|---:|
| 1d | 1.9558 | 0.81648227 → 0.81643592 | -0.0057% | -1.0538% | -0.0538% | 2.2769% |
| 7d | 7.1490 | 0.81630679 → 0.81643592 | 0.0158% | 0.8108% | 1.9009% | 2.1802% |
| 14d | 14.0825 | 0.81604358 → 0.81643592 | 0.0481% | 1.2536% | 2.3929% | 2.2344% |
| 30d | 30.0610 | 0.81549633 → 0.81643592 | 0.1152% | 1.4080% | 2.5644% | 2.3078% |
| 90d | 90.8089 | 0.81601928 → 0.81643592 | 0.0511% | 0.2054% | 1.2282% | 2.4339% |
| 120d | 120.8435 | 0.81482636 → 0.81643592 | 0.1975% | 0.5978% | 1.6643% | 2.4391% |
| 180d | | | | n/a | n/a | n/a |

## Since inception

- Span: **164.68d**
- ETH base net: **2.6738%** (gross est. 3.9709%)
- stETH base net: **0.2127%** (gross est. 1.2364%)
- Staking (stEthPerToken): **2.4559%**

## Notes

1. UI APY was not used.
2. Previous equal ETH/stETH numbers used `wstETH*stEthPerToken` as stETH base (still includes staking).
3. 180d unavailable while history < 180d.

Artifacts: `results/apy_results.json`, `results/APY_REPORT.zh.md`
