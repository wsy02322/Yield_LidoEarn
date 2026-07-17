# Lido EarnETH Independent APY Audit

- Generated (UTC): `2026-07-17T10:33:10Z`
- Tip block: `25551831` (`2026-07-17T10:32:59Z`)
- First oracle report: block `24370550` (`2026-02-02T17:04:47Z`)
- History span: **164.68 days**
- earnETH supply: **79666.0376**

## Fees (on-chain FeeManager, not UI copy)

| Fee | D6 | Rate |
|---|---:|---:|
| Protocol (platform/management) | 10000 | 1.00% / year |
| Performance | 100000 | 10.00% of gains |
| Deposit | 0 | 0.00% |
| Redeem | 0 | 0.00% |

- Fee base asset: `0xEeeeeEeeeEeEeeEeEeEeeEEEeeeeEeeeeeeeEEeE`
- Fee recipient: `0xcCf2daba8Bb04a232a2fDA0D01010D4EF6C69B85`

**Net APY** is computed from oracle price path and is already after share-minted protocol/performance fees.
**Gross APY (est.)** reverse-applies the fee model; treat as approximate.

## ETH base (unit of account = ETH)

| Window | Available | dt (days) | Assets/share start → end | Period return | Net APY | Gross APY est. |
|---:|:---:|---:|---|---:|---:|---:|
| 1d | yes | 1.9558 | 1.01191169 → 1.01197632 | 0.0064% | 1.1992% | 2.3324% |
| 7d | yes | 7.1490 | 1.01138893 → 1.01197632 | 0.0581% | 3.0087% | 4.3430% |
| 14d | yes | 14.0825 | 1.01062800 → 1.01197632 | 0.1334% | 3.5160% | 4.9067% |
| 30d | yes | 30.0610 | 1.00891409 → 1.01197632 | 0.3035% | 3.7483% | 5.1647% |
| 90d | yes | 90.8089 | 1.00542667 → 1.01197632 | 0.6514% | 2.6442% | 3.9380% |
| 120d | yes | 120.8435 | 1.00195512 → 1.01197632 | 1.0002% | 3.0516% | 4.3906% |
| 180d | no | | | | n/a | n/a |

## stETH base (unit of account = stETH via wstETH·stEthPerToken)

| Window | Available | dt (days) | Assets/share start → end | Period return | Net APY | Gross APY est. | Implied staking APY |
|---:|:---:|---:|---|---:|---:|---:|---:|
| 1d | yes | 1.9558 | 1.01191169 → 1.01197632 | 0.0064% | 1.1992% | 2.3324% | 2.2769% |
| 7d | yes | 7.1490 | 1.01138893 → 1.01197632 | 0.0581% | 3.0087% | 4.3430% | 2.1802% |
| 14d | yes | 14.0825 | 1.01062800 → 1.01197632 | 0.1334% | 3.5160% | 4.9067% | 2.2344% |
| 30d | yes | 30.0610 | 1.00891409 → 1.01197632 | 0.3035% | 3.7483% | 5.1647% | 2.3078% |
| 90d | yes | 90.8089 | 1.00542667 → 1.01197632 | 0.6514% | 2.6442% | 3.9380% | 2.4339% |
| 120d | yes | 120.8435 | 1.00195512 → 1.01197632 | 1.0002% | 3.0516% | 4.3906% | 2.4391% |
| 180d | no | | | | n/a | n/a | n/a |

## Supplemental: wstETH strategy alpha (not requested base, for audit context)

Growth in **wstETH per share** only — approximates DeFi strategy yield versus holding wstETH/stETH.

| Window | Net APY | Gross APY est. |
|---:|---:|---:|
| 1d | -1.0538% | -0.0538% |
| 7d | 0.8108% | 1.9009% |
| 14d | 1.2536% | 2.3929% |
| 30d | 1.4080% | 2.5644% |
| 90d | 0.2054% | 1.2282% |
| 120d | 0.5978% | 1.6643% |
| 180d | n/a | n/a |

## Notes

1. UI at stake.lido.fi was not used as a data source.
2. At oracle settlement blocks, ETH and stETH bases match exactly (oracle ETH ↔ wstETH·stEthPerToken consistent).
3. Window **180d** unavailable: vault oracle history starts 2026-02-02 (~164.7d span).
4. Nominal 1d window has actual dt ≈ 1.96d due to ~daily oracle cadence.
5. Since-inception (~164.7d) net APY ≈ **2.6738%** (gross est. ≈ 3.9709%).

Artifacts: `results/apy_results.json`, `data/snapshots.json`, `results/APY_REPORT.zh.md`
