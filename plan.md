# Crypto Futures AI Scanner

## Goal

Build a high-performance crypto futures market scanner that:

- scans top liquid Binance futures pairs
- identifies high-quality LONG and SHORT setups
- ranks signals by confidence
- sends Telegram alerts
- avoids duplicate spam
- filters weak/ranging markets
- runs asynchronously for maximum speed

---

# Core Features

## Market Scanner
- Scan top 30–50 liquid USDT perpetual futures pairs
- Fetch candles asynchronously
- Reduce scan time massively
- Handle Binance API failures gracefully

---

# Indicators

## Trend
- EMA 50
- EMA 200

## Momentum
- MACD
- Fresh crossover detection
- Histogram expansion

## Volatility
- ATR

## Trend Confirmation
- Proper Supertrend implementation

## Volume
- Volume spike detection
- Relative volume filter

---

# Filters

## Market Regime Filter
Avoid:
- sideways markets
- low ATR environments
- low momentum

Detect:
- trending markets
- breakout conditions

---

# Risk Management

## Dynamic Stop Loss
- ATR-based stop loss
- Optional swing-based SL

## Risk Reward
- Minimum 1:2 RR

---

# Telegram Alerts

## Features
- Separate LONG and SHORT messages
- Delete previous messages before sending new ones
- Prevent duplicate alerts
- Send ranked top 5 setups

---

# Performance Goals

## Async Scanning
Use:
- asyncio
- aiohttp

Goal:
- scan all pairs concurrently
- minimize total scan time

---

# Duplicate Signal Prevention

Store:
- previous signals
- timestamps
- cooldown periods

Avoid:
- sending same signal repeatedly

---

# Architecture

cryptobot/
│
├── main.py
├── scanner/
│   ├── market_scanner.py
│   ├── async_fetcher.py
│   ├── profiles.py
│
├── dashboard/
│   ├── app.py
│   ├── static/
│
├── indicators/
│   ├── ema.py
│   ├── macd.py
│   ├── atr.py
│   ├── supertrend.py
│
├── filters/
│   ├── market_regime.py
│   ├── duplicate_filter.py
│
├── tg/
│   ├── telegram_sender.py
│
├── config/
│   ├── settings.py
│
├── cache/
│   ├── message_ids.json
│
├── logs/
│
└── requirements.txt

---

# Tech Stack

## Language
Python 3.12+

## Libraries
- aiohttp
- asyncio
- pandas
- ta
- python-telegram-bot
- python-dotenv

---

# Strategy Logic

## LONG Setup

Conditions:
- Price > EMA200
- EMA50 > EMA200
- Supertrend bullish
- Fresh MACD bullish crossover
- RSI above profile floor
- ATR/close above profile threshold
- Market trending

---

## SHORT Setup

Conditions:
- Price < EMA200
- EMA50 < EMA200
- Supertrend bearish
- MACD bearish momentum
- RSI inside profile band
- ATR/close above profile threshold
- Market trending

---

# Future Improvements

## AI Layer
- Market commentary
- Confidence explanation
- Sentiment analysis

## Dashboard
- aiohttp backend
- Static HTML/CSS/canvas frontend
- High / Medium / Low scan profiles
- Binance chart navigation
- Manual Telegram send after review

## Backtesting
- Historical testing
- Win rate analysis
- Pair performance analytics

---

# Development Priorities

## Phase 1
- Async scanner
- Stable indicators
- Telegram alerts
- Duplicate prevention

## Phase 2
- Market regime filtering
- Better scoring
- Multi-timeframe confirmation

## Phase 3
- Dashboard
- Analytics
- AI enhancements
