# How to run the Crypto Indicator Bot

The bot performs **one scan per execution**: it pulls liquid **Binance USDT-M futures** pairs, computes indicators (EMA, MACD, ATR, Supertrend), applies filters and rules, then sends **two Telegram messages** (long setups and short setups). It exits when the scan finishes.

## Prerequisites

- **Python 3.10+** (3.12 is known to work with the project’s `venv`).
- A **Telegram bot** from [@BotFather](https://t.me/BotFather) and a **chat ID** where the bot may post (user DM or channel; the bot must be allowed to send messages there).
- **Network access** to `https://fapi.binance.com` and Telegram’s API.

## 1. Clone and enter the project

```bash
cd "/path/to/Crypto Indicator Bot"
```

## 2. Create and activate a virtual environment

**macOS / Linux**

```bash
python3 -m venv venv
source venv/bin/activate
```

**Windows (PowerShell)**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

## 3. Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

## 4. Configure environment variables

Create a file named **`.env`** in the project root (same directory as `main.py`). Git ignores this file so secrets are not committed.

Required variables:

| Variable | Description |
|----------|-------------|
| `TELEGRAM_TOKEN` | Bot token from BotFather, e.g. `123456789:AAH...` |
| `TELEGRAM_CHAT_ID` | Numeric chat ID (often negative for supergroups/channels), e.g. `-1001234567890` |

Example **`.env`** (replace with your real values):

```env
TELEGRAM_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here
```

Optional: copy from the template if you added one:

```bash
cp .env.example .env
# then edit .env
```

## 5. Run the scanner

From the project root, with the virtual environment **activated**:

```bash
python main.py
```

You should see **`Scan complete.`** in the terminal when Binance requests and Telegram sends succeed. Check your Telegram chat for the long/short messages.

## 6. Run the visual dashboard

The dashboard opens without scanning immediately. Pick a projection level, click
**Run Scan**, review the selected LONG/SHORT symbols on the chart, then click
**Send Alerts** only if you want those reviewed results posted to Telegram.

```bash
python -m dashboard.app
```

Then open:

```text
http://127.0.0.1:8080
```

Projected candles are a visual continuation based on the active setup's ATR, Supertrend
direction, MACD histogram, and recent drift. They are dimmed on the chart so they remain
visually separate from real Binance candles.

Each loaded chart also includes a **Binance chart** link for the active symbol.

Projection levels:

- `High` — strict selection for fewer, cleaner trades: stronger ATR regime, tighter RSI
  bands, candle confirmation, and extra EMA/ATR trend separation.
- `Medium` — balanced selection that mirrors the configured notification strategy.
- `Low` — exploratory selection with looser filters for more early or weaker setups.

The indicator calculation windows do not change between projection levels: EMA 50/200,
MACD 12/26/9, ATR 14, Supertrend 3x, and RSI 14 stay fixed. High/Medium/Low changes the
filters around those indicator values and the visual projection pace.

### Scheduling repeated runs

`main.py` does **not** loop by itself. To scan every N minutes, use **cron**, **systemd timers**, **launchd**, or a small host-side scheduler that runs `python main.py` repeatedly.

Example **cron** (every 15 minutes; adjust paths):

```cron
*/15 * * * * cd /path/to/Crypto\ Indicator\ Bot && /path/to/venv/bin/python main.py >> /path/to/logs/scanner.log 2>&1
```

## 7. Troubleshooting

| Symptom | What to check |
|--------|----------------|
| Import or module errors | Virtualenv active? `pip install -r requirements.txt` completed? |
| `TELEGRAM_TOKEN` / `CHAT_ID` issues | `.env` in project root; no quotes needed unless values contain spaces; bot added to the channel if posting to a channel. |
| No Telegram message but “Scan complete.” | Possible empty long/short lists (no symbols matched). Still sends two messages (including “No strong … setups”). |
| Binance errors in console | Rate limits, symbol changes, or network/firewall blocking `fapi.binance.com`. |
| `cache/` errors | The app writes `cache/message_ids.json` for message cleanup. Ensure the process can create/write the `cache` directory. |

## Tuning behavior (optional)

Scanner knobs live in **`config/settings.py`** (not in `.env` by default), for example:

- `INTERVAL` — kline timeframe (default `15m`).
- `CANDLE_LIMIT` — number of candles per symbol (default `250`).
- `TOP_PAIRS` — how many top-volume USDT pairs to scan.
- `TOP_SIGNALS` — max long and max short rows shown in the dashboard and Telegram.

After edits, run `python main.py` again to pick up changes.
