# Binance Futures Testnet Trading Bot

A lightweight Python CLI application for placing orders on the **Binance USDT-M Futures Testnet**.

Supports **MARKET**, **LIMIT**, and **STOP_MARKET** (bonus) order types with structured logging, clean error handling, and a layered codebase.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST API wrapper (signing, HTTP, error types)
│   ├── orders.py          # Order placement logic & response formatting
│   ├── validators.py      # Input validation
│   └── logging_config.py  # Rotating file + console logger setup
├── cli.py                 # CLI entry point (argparse)
├── logs/
│   └── trading_bot.log    # Sample log output
├── README.md
└── requirements.txt
```

---

## Setup

### 1. Get Testnet Credentials

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in with a GitHub account.
3. Under **API Keys**, generate a new key pair.
4. Copy your **API Key** and **Secret Key**.

### 2. Clone / Unzip

```bash
unzip trading_bot.zip
cd trading_bot
```

### 3. Create a Virtual Environment (recommended)

```bash
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
```

### 4. Install Dependencies

```bash
pip install -r requirements.txt
```

Only `requests` is required – no third-party Binance SDK needed.

### 5. Set Environment Variables

```bash
export BINANCE_API_KEY="your_testnet_api_key"
export BINANCE_API_SECRET="your_testnet_api_secret"
```

On Windows (PowerShell):

```powershell
$Env:BINANCE_API_KEY="your_testnet_api_key"
$Env:BINANCE_API_SECRET="your_testnet_api_secret"
```

---

## How to Run

All commands use the `cli.py` entry point:

```
python cli.py <COMMAND> [OPTIONS]
```

### Place a MARKET order

```bash
# BUY 0.001 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# SELL 0.01 ETH at market price
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.01
```

### Place a LIMIT order

```bash
# SELL 0.01 ETH at $3,500 (GTC)
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.01 --price 3500

# BUY 0.002 BTC at $55,000
python cli.py place --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.002 --price 55000
```

### Place a STOP_MARKET order (Bonus)

```bash
# Trigger a BUY at market once BTC hits $65,000
python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.001 --stop-price 65000

# Trigger a SELL at market once ETH drops to $3,000
python cli.py place --symbol ETHUSDT --side SELL --type STOP_MARKET --quantity 0.01 --stop-price 3000
```

### View Open Orders

```bash
# All open orders
python cli.py open-orders

# Filtered by symbol
python cli.py open-orders --symbol BTCUSDT
```

### Account Summary

```bash
python cli.py account
```

### Adjust Log Verbosity

```bash
# Show full DEBUG output (includes raw request/response bodies)
python cli.py place --log-level DEBUG --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

---

## Example Output

```
════════════════════════════════════════════════════════════
  BINANCE FUTURES TESTNET — PLACE ORDER
════════════════════════════════════════════════════════════
────────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────────
  Symbol:     BTCUSDT
  Side:       BUY
  Order_type: MARKET
  Quantity:   0.001
────────────────────────────────────────────────────────────
  ORDER RESPONSE
────────────────────────────────────────────────────────────
  orderId:      4082684030
  symbol:       BTCUSDT
  side:         BUY
  type:         MARKET
  origQty:      0.001
  executedQty:  0.001
  avgPrice:     57821.30
  status:       FILLED
────────────────────────────────────────────────────────────
  ✅  Order placed successfully!
════════════════════════════════════════════════════════════
```

---

## Logging

Logs are written to `logs/trading_bot.log` (rotating, max 5 × 5 MB).

- **INFO** level: order lifecycle events, validation outcomes.
- **DEBUG** level: full HTTP request/response bodies (enable with `--log-level DEBUG`).
- **WARNING/ERROR** level: validation failures, API errors, network issues.

Sample log (see `logs/trading_bot.log` for full examples):

```
2025-07-10T09:12:01 | INFO     | trading_bot.orders | Order placed successfully | orderId=4082684030 status=FILLED executedQty=0.001 avgPrice=57821.30
```

---

## Assumptions & Notes

| Item | Detail |
|---|---|
| Testnet only | The bot is hard-coded to `https://testnet.binancefuture.com`. Change `BASE_URL` in `client.py` for mainnet (not recommended without additional safeguards). |
| USDT-M perpetuals | Only symbols ending in `USDT` are accepted by the validator. |
| Credentials | Loaded exclusively from environment variables (`BINANCE_API_KEY`, `BINANCE_API_SECRET`). Never hard-code secrets. |
| Time sync | The client uses the local system clock. If your clock is far off, Binance will reject requests with error `-1021`. Run `ntpdate` or use the OS time-sync service to fix this. |
| Quantity precision | Binance enforces per-symbol quantity step sizes. If you get a filter error, adjust your quantity to match the symbol's `LOT_SIZE` filter (visible in `/fapi/v1/exchangeInfo`). |
| Python version | Tested on Python 3.10+. Requires Python 3.8+ (uses `from __future__ import annotations`). |

---

## Running Tests (manual)

```bash
# Confirm connectivity (no auth needed)
python -c "from bot.client import BinanceClient; c = BinanceClient('',''); print(c.get_server_time())"

# Validate inputs without hitting the API
python -c "from bot.validators import validate_all; print(validate_all('BTCUSDT','BUY','LIMIT',0.001,55000))"
```

---

## Dependencies

| Package | Version | Purpose |
|---|---|---|
| requests | ≥ 2.31 | HTTP client for REST API calls |

No Binance SDK is required.
