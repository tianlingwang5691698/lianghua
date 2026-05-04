# Strategy Optimizer

本目录引用 Karpathy autoresearch 的核心思路：候选方案 -> 执行验证 -> 评分 -> 排行榜。

边界：
- 只做研究排名。
- 不下单，不调用 broker，不改策略默认值。
- 候选参数必须通过回测指标和持股时间约束评分。

运行：

```bash
PYTHONPATH=.:apps/api python3 strategy_optimizer/generate_candidates.py
PYTHONPATH=.:apps/api python3 strategy_optimizer/search_strategy_candidates.py --random-symbols 12 --seed 20260504
```

输出：

```text
strategy_optimizer/artifacts/leaderboard.json
```

候选配置放在：

```text
strategy_optimizer/candidates/*.json
```

默认会从 `data/cache/market` 里按候选周期随机抽样股票，避免只验证少数固定标的。
`--seed` 用于复现实验；`--random-symbols 0` 才会只使用候选文件里的固定股票。

候选按 `playbook` 评分，不绑定某一个策略名：

- `intraday_quick`: 30m/60m 超短，重点惩罚持股过长、回撤和负收益。
- `main_wave_swing`: 日K主升，允许更长持仓，但仍要求正收益和样本数。
- `rebound`: 反弹基准，用于和主升候选做横向对照。
