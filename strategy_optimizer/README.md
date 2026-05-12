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

重点读取：

- `best_by_period.15m`
- `best_by_period.30m`
- `best_by_period.60m`
- `best_by_period.day`

每个级别单独排名，不能用总榜平均分替代周期策略选择。

候选配置放在：

```text
strategy_optimizer/candidates/*.json
```

默认会从 `data/cache/market` 里按候选周期随机抽样股票，避免只验证少数固定标的。
`--seed` 用于复现实验；`--random-symbols 0` 才会只使用候选文件里的固定股票。
默认会读取 `data/research/events.json` 的本地新闻/公告缓存，把研究分转成小幅 `research_bonus` 参与排名；如只看纯技术分，可加 `--no-research-score`。

候选按 `playbook` 评分，不绑定某一个策略名：

- `intraday_quick`: 30m/60m 超短，重点惩罚持股过长、回撤和负收益。
- `main_wave_swing`: 日K主升，允许更长持仓，但仍要求正收益和样本数。
- `rebound`: 反弹基准，用于和主升候选做横向对照。

策略族拆分：

- `short_quick_v1`: 独立超短策略，只用于 15m/30m/60m，目标是低回撤、短持仓、正期望。
- `main_wave_trend_v2/v3`: 主升策略，主要用于日K/波段，不再作为超短默认研究对象。

每个案例输出：

- `technical_score`: 只看回测表现和打法约束。
- `research_score`: 板块、核心股、新闻、公告、价值、风险的研究分。
- `research_bonus`: 研究分换算成排序加分，权重较小，不能覆盖负收益策略。
- `entry_filter`: 候选声明的入场结构过滤记录，例如趋势强度、放量质量、追高限制。

扩展研究缓存必须显式允许联网：

```bash
PYTHONPATH=.:apps/api python3 scripts/warm_research_market_cache.py --provider tencent --allow-network --periods day,30m --limit 20000
```

30m 高收益研究复现命令：

```bash
PYTHONPATH=.:apps/api python3 strategy_optimizer/optimize_60m_return.py \
  --period 30m \
  --symbol-filter strong \
  --entry-filter-mode relative \
  --profile breakout-chase \
  --target-return 0.05 \
  --target-win-rate 0.35 \
  --min-closed-trades 2 \
  --trials 16000 \
  --random-symbols 32 \
  --seed 20260512 \
  --write-best strategy_optimizer/candidates/optimized_30m_5pct_relative_strength_expanded.json
```

30m 稳定候选泛化验证：

```bash
PYTHONPATH=.:apps/api python3 strategy_optimizer/validate_return_candidate.py \
  strategy_optimizer/candidates/optimized_30m_stable_2pct_relative_strength.json \
  --period 30m \
  --symbol-filter strong \
  --random-symbols 16 \
  --seeds 20260521,20260522,20260523,20260524,20260525 \
  --target-return 0.02 \
  --target-win-rate 0.58 \
  --min-closed-trades 4
```

解释：

- `symbol-filter elite` 用于验证最强前置选股池。
- `symbol-filter strong` 用于验证强势池打法。
- `symbol-filter all` 用于压力测试全市场泛化。
- 强势池通过不代表全市场稳定，候选仍然是研究信号，不能直接变成交易默认。

elite 选股池解释报告：

```bash
PYTHONPATH=.:apps/api python3 strategy_optimizer/rank_elite_pool.py --period 30m --top 12
```

输出：

```text
strategy_optimizer/artifacts/30m_elite_strength_pool.json
```

60m elite 收益候选复现命令：

```bash
PYTHONPATH=.:apps/api python3 strategy_optimizer/optimize_60m_return.py \
  --period 60m \
  --symbol-filter elite \
  --entry-filter-mode any \
  --profile stable-2pct \
  --target-return 0.015 \
  --target-win-rate 0.55 \
  --min-closed-trades 2 \
  --trials 8000 \
  --seed 20260605 \
  --write-best strategy_optimizer/candidates/optimized_60m_elite_15pct_return.json
```

当前 60m 候选仍是研究候选：elite/strong 池表现优于全市场，不能直接作为全市场默认策略。

30m elite 5% 收益候选复现命令：

```bash
PYTHONPATH=.:apps/api python3 strategy_optimizer/optimize_60m_return.py \
  --period 30m \
  --symbol-filter elite \
  --entry-filter-mode any \
  --profile high-coverage-return \
  --target-return 0.05 \
  --target-win-rate 0.55 \
  --min-closed-trades 4 \
  --trials 20000 \
  --random-symbols 16 \
  --seed 20260511 \
  --stop-after-targets 5 \
  --write-best strategy_optimizer/candidates/optimized_30m_elite_5pct_return.json
```

当前 30m 5% 候选只通过 elite 池：elite 平均收益 5.31%，strong 验证降至 3.89%，all-market 验证降至 0.70%。因此它是精英池研究候选，不是通用默认策略。

30m elite 池宽度扫描：

```bash
PYTHONPATH=.:apps/api python3 strategy_optimizer/sweep_elite_pool.py \
  strategy_optimizer/candidates/optimized_30m_elite_5pct_return.json \
  --period 30m \
  --widths 4,6,8,10,12,15,20,30,45 \
  --target-return 0.05 \
  --target-win-rate 0.55 \
  --min-closed-trades 4
```

当前最佳池宽是 Top 8：平均收益 5.31%，胜率 80.39%，平均交易 4.38。Top 10 降至 4.71%，Top 15 降至 3.89%，说明 5% 候选必须绑定极窄精英池。

30m elite Top 12 dynamic pool export:

```bash
PYTHONPATH=.:apps/api python3 strategy_optimizer/export_elite_pool.py \
  strategy_optimizer/candidates/optimized_30m_elite_top12_candidate.json \
  --period 30m \
  --width 12 \
  --target-return 0.05 \
  --target-win-rate 0.55 \
  --min-closed-trades 4 \
  --max-holding-days 5
```

This exports the current daily-strength-ranked Top 12 pool and validates the 30m elite candidate on that pool. It is research-only and does not change dashboard defaults or broker execution.
