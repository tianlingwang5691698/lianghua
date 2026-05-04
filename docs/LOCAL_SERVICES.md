# Local Fixed Services

固定入口：

- Trading panel: `http://localhost:13001/trading`
- API: `http://127.0.0.1:18082`

启动：

```bash
make panel
```

停止：

```bash
make panel-stop
```

状态：

```bash
make panel-status
```

生成本地历史复盘样本：

```bash
make seed-daily-plan-history
```

运行方式：

- API 使用 `uvicorn --reload`，修改 `apps/api` 或 `packages` 后自动重载。
- Web 使用 `next dev`，修改 `apps/web` 后自动热更新。
- macOS 默认通过 `launchctl` 常驻拉起，避免启动命令结束后服务被清理。
- 日志在 `.codex/logs/`。
- 状态以端口监听为准；非 macOS fallback 会写 PID 文件到 `.codex/pids/`。

默认仍是模拟盘/纸面交易；该脚本不会启用实盘下单。
