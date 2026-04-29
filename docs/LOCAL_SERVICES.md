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

运行方式：

- API 使用 `uvicorn --reload`，修改 `apps/api` 或 `packages` 后自动重载。
- Web 使用 `next dev`，修改 `apps/web` 后自动热更新。
- 日志在 `.codex/logs/`。
- PID 文件在 `.codex/pids/`。

默认仍是模拟盘/纸面交易；该脚本不会启用实盘下单。
