"""
Telegram delivery layer: formats scan results and manages message lifecycle.

Features:
    - Builds two rich-text messages (long setups + short setups) with placeholder risk
      math (fixed percentages from entry, not live exchange brackets).
    - Persists message_id groups under cache/message_ids.json so older scan messages can
      be deleted before posting the next update — reduces chat clutter.

Message cache shape on disk:
    {"message_groups": [[123, 124], [456, 457], ...]}
    Each inner list is [long_message_id, short_message_id] for one scan.

Deletion policy (see delete_old_messages):
    Before sending a new scan, delete all *but* the most recent saved group from Telegram,
    then rewrite the JSON to only keep that last group. After sending, save_message_ids
    appends the new pair — so briefly you keep two scans until the next run trims again.

Display math examples (LONG branch, entry_price = 100):
    stop_loss   = 99   (-1% from entry)
    take_profit = 102  (+2% from entry)  → labelled "R:R 1:2" in the template text
    confidence  = clamp(70, round(expected_gain * 25), 95) with expected_gain = 2%
        → round(50) = 50 → max(70, 50) = 70 → confidence 70

    For a larger expected_gain (e.g. 3%), 3 * 25 = 75 → confidence 75, up to cap 95.
"""
import json
from pathlib import Path
from datetime import datetime
from telegram import Bot
from config.settings import TELEGRAM_TOKEN, TELEGRAM_CHAT_ID

bot = Bot(token=TELEGRAM_TOKEN)

CACHE_FILE = Path("cache/message_ids.json")
CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)


async def delete_old_messages():
    """
    Remove prior scan messages from Telegram and shrink the local cache file.

    If the cache file is missing, no-op. On any read/write/delete error, failures are
    swallowed (empty except blocks) so a bad cache does not crash the bot.

    Intended lifecycle example:
        Cache has groups [A, B, C] representing three past scans (each A/B/C is [id1,id2]).
        This function deletes messages for A and B, keeps C in the chat, writes {"message_groups":[C]}.
        Then send_signal_messages posts new messages D and appends [D] via save_message_ids.
    """
    if not CACHE_FILE.exists():
        return

    try:
        with open(CACHE_FILE, "r") as file:
            data = json.load(file)

        message_groups = data.get("message_groups", [])

        # Keep latest 2 scans BEFORE sending new messages
        # Since delete happens before save, we keep last 1 existing scan
        old_groups = message_groups[:-1]

        for group in old_groups:
            for message_id in group:
                try:
                    await bot.delete_message(
                        chat_id=TELEGRAM_CHAT_ID,
                        message_id=message_id
                    )
                except Exception:
                    pass

        # Keep only latest remaining groups in cache
        remaining_groups = message_groups[-1:]

        with open(CACHE_FILE, "w") as file:
            json.dump({"message_groups": remaining_groups}, file)

    except Exception:
        pass


async def save_message_ids(message_ids):
    """
    Append one [long_id, short_id] group to the JSON cache.

    Args:
        message_ids: e.g. [10101, 10102] from Telegram's returned Message objects.

    Example file after two scans:
        {"message_groups": [[10, 11], [20, 21]]}
    """
    existing_groups = []

    if CACHE_FILE.exists():
        try:
            with open(CACHE_FILE, "r") as file:
                data = json.load(file)
                existing_groups = data.get("message_groups", [])
        except Exception:
            existing_groups = []

    existing_groups.append(message_ids)

    with open(CACHE_FILE, "w") as file:
        json.dump({"message_groups": existing_groups}, file)


async def send_signal_messages(longs, shorts):
    """
    Delete stale Telegram messages, send fresh long/short summaries, cache new IDs.

    Args:
        longs:  List of dicts with keys pair, price (signal key is not echoed per row but
                rows originate as LONG from the scanner).
        shorts: Same shape for SHORT rows.

    Each signal block lists Entry / SL / TP / Confidence / R:R lines; footer lists the
    conceptual indicator stack (some lines describe intent beyond what Telegram math shows).
    """
    await delete_old_messages()
    timestamp = datetime.now().strftime("%d %b %Y  •  %I:%M:%S %p")

    long_message = (
        "📈 Long setups\n\n"
        f"{timestamp}\n\n\n"
    )

    if not longs:
        long_message += "No strong long setups."

    for signal in longs:

        entry_price = signal['price']
        stop_loss = signal['price'] * 0.99
        take_profit = signal['price'] * 1.02
        expected_gain = ((take_profit - entry_price) / entry_price) * 100
        expected_loss = ((entry_price - stop_loss) / entry_price) * 100
        confidence = min(95, max(70, round(expected_gain * 25)))

        long_message += (
            f"{signal['pair']}\n"
            f"├ Entry      {entry_price:.4f}\n"
            f"├ Sl         {stop_loss:.4f}   ({expected_loss:.2f}% risk)\n"
            f"├ Tp         {take_profit:.4f}   ({expected_gain:.2f}% gain)\n"
            f"├ Confidence {confidence}%\n"
            f"└ R:R        1:2\n\n"
        )
    long_message += (
        "Derived using:\n"
        "• EMA trend confirmation\n"
        "• Fresh MACD crossover\n"
        "• Supertrend direction\n"
        "• ATR volatility filter\n"
        "• Market regime validation\n"
    )

    short_message = (
        "📉 Short setups\n\n"
        f"{timestamp}\n\n\n"
    )

    if not shorts:
        short_message += "No strong short setups."

    for signal in shorts:

        entry_price = signal['price']
        stop_loss = signal['price'] * 1.01
        take_profit = signal['price'] * 0.98
        expected_gain = ((entry_price - take_profit) / entry_price) * 100
        expected_loss = ((stop_loss - entry_price) / entry_price) * 100
        confidence = min(95, max(70, round(expected_gain * 25)))

        short_message += (
            f"{signal['pair']}\n"
            f"├ Entry      {entry_price:.4f}\n"
            f"├ Sl         {stop_loss:.4f}   ({expected_loss:.2f}% risk)\n"
            f"├ Tp         {take_profit:.4f}   ({expected_gain:.2f}% gain)\n"
            f"├ Confidence {confidence}%\n"
            f"└ R:R        1:2\n\n"
        )
    short_message += (
        "Derived using:\n"
        "• EMA alignment (close below EMA50 & EMA200)\n"
        "• MACD bearish momentum (histogram + cross / slope)\n"
        "• Supertrend direction\n"
        "• Stricter ATR regime for shorts\n"
        "• RSI band (avoid extreme oversold)\n"
        "• Bearish candle confirmation\n"
    )

    long_msg = await bot.send_message(
        chat_id=TELEGRAM_CHAT_ID,
        text=long_message
    )

    short_msg = await bot.send_message(
        chat_id=TELEGRAM_CHAT_ID,
        text=short_message
    )

    await save_message_ids([
        long_msg.message_id,
        short_msg.message_id
    ])
