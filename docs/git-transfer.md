# Git Transfer

Current branch:

```bash
git branch --show-current
```

Create a portable full-history bundle:

```bash
git bundle create quant-trading-main.bundle --all
git bundle verify quant-trading-main.bundle
```

Clone on another computer:

```bash
git clone quant-trading-main.bundle quant-trading
cd quant-trading
git status
```

For normal push/pull, add a remote repository:

```bash
git remote add origin <REMOTE_URL>
git push -u origin main --tags
```

