# Crypto Futures AI Scanner

Scans **Binance USDT-M perpetual** markets with technical indicators, plots selected
LONG / SHORT setups in a local dashboard, and can post reviewed summaries to Telegram.

## Quick start

1. Create a venv, install deps: `pip install -r requirements.txt`
2. Copy `.env.example` to `.env` and set `TELEGRAM_TOKEN` and `TELEGRAM_CHAT_ID`
3. Run the dashboard: `python -m dashboard.app`
4. Open `http://127.0.0.1:8080`, choose High / Medium / Low, then click **Run Scan**

For the original direct Telegram run, use `python main.py`.

## Project map

- `dashboard/` — local aiohttp web UI, chart rendering, Binance chart navigation, Telegram send action.
- `scanner/` — Binance pair discovery, kline fetch, indicator application, profile-based signal rules.
- `scanner/profiles.py` — High / Medium / Low profile definitions. Indicator windows stay fixed; profiles tune filters and projection shape.
- `indicators/` — EMA, MACD, ATR, Supertrend, RSI calculations.
- `tg/` — Telegram message formatting, send/delete behavior, message ID cache.
- `config/settings.py` — credentials and strategy defaults used by the Medium profile.

**Full instructions** (scheduling, troubleshooting, tuning): see **[HOW_TO_RUN.md](HOW_TO_RUN.md)**.

## Diagrams

C4 diagrams live under **`diagram/`** (PlantUML and Mermaid).

## Publishing to GitHub

The project is a Git repo on **`main`** with an initial commit (`.env` and `venv/` are not tracked).

1. Log in to GitHub (one-time): run `gh auth login` and follow the prompts (browser or device code).
2. From the project root, create the remote repo and push:

```bash
cd "/Users/ajmal/repo/Crypto Indicator Bot"
gh repo create crypto-indicator-bot --public --source=. --remote=origin --push
```

Change the repo name if you like. If the empty repo already exists on GitHub, add the remote and push:

```bash
git remote add origin https://github.com/YOUR_USER/crypto-indicator-bot.git
git push -u origin main
```
