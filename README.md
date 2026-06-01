# Binance Futures Testnet Trading Bot

A clean, production-quality Python trading bot that places **Market**, **Limit**, and **Stop-Market** orders on the **Binance Futures Testnet (USDT-M)** via a structured CLI.

---

## Features

| Feature | Details |
|---|---|
| Order types | MARKET, LIMIT, STOP\_MARKET, STOP |
| Sides | BUY, SELL |
| CLI | `argparse` — subcommands: `place`, `balance`, `orders`, `cancel` |
| Validation | Symbol, side, type, quantity, price — detailed error messages |
| Logging | Dual-handler (console + timestamped file) with DEBUG/INFO levels |
| Error handling | API errors, network failures, invalid input — all caught gracefully |
| Credentials | `.env` file or environment variables — never hardcoded |
| Bonus | Stop-Market order type (3rd order type) |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package marker
│   ├── client.py            # Binance REST client (HMAC-signed requests)
│   ├── orders.py            # Order logic + pretty-print output
│   ├── validators.py        # Input validation layer
│   └── logging_config.py   # Dual-handler logging setup
├── cli.py                   # CLI entry point (argparse)
├── logs/                    # Auto-created; holds timestamped log files
│   ├── market_order_sample.log
│   ├── limit_order_sample.log
│   └── stop_market_order_sample.log
├── .env.example             # Credential template — copy to .env
├── requirements.txt
└── README.md
```

---

## Setup

### 1 — Register on Binance Futures Testnet

1. Go to [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Sign up / log in
3. Navigate to **API Management** → generate a new key pair
4. Copy your **API Key** and **Secret Key**

### 2 — Install Python dependencies

```bash
# Navigate to the project directory
cd trading_bot

# (Recommended) create a virtual environment
python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -r requirements.txt
```

### 3 — Configure credentials

```bash
# Copy the template
copy .env.example .env     # Windows
# cp .env.example .env     # macOS/Linux

# Edit .env and fill in your keys:
# BINANCE_API_KEY=your_testnet_api_key_here
# BINANCE_API_SECRET=your_testnet_api_secret_here
```

> **Never commit your `.env` file to version control.**

Alternatively, pass credentials directly via flags:
```bash
python cli.py --api-key YOUR_KEY --api-secret YOUR_SECRET place ...
```

---

## How to Run

All commands are run from inside the `trading_bot/` directory.

### Place a Market Order

```bash
# BUY 0.01 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

# SELL 0.5 ETH at market price
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.5
```

### Place a Limit Order

```bash
# SELL 0.1 ETH at $2500 limit (Good-Till-Cancelled)
python cli.py place --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 2500

# BUY 0.01 BTC at $60,000 limit
python cli.py place --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.01 --price 60000
```

### Place a Stop-Market Order (Bonus)

```bash
# Trigger a BUY if BTC rises to $70,000
python cli.py place --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 70000

# Trigger a SELL if BTC drops to $60,000
python cli.py place --symbol BTCUSDT --side SELL --type STOP_MARKET --quantity 0.01 --stop-price 60000
```

### Dry Run (no order sent)

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --dry-run
```

### Check Account Balances

```bash
python cli.py balance
```

### List Open Orders

```bash
python cli.py orders                     # All symbols
python cli.py orders --symbol BTCUSDT   # Filter by symbol
```

### Cancel an Order

```bash
python cli.py cancel --symbol BTCUSDT --order-id 4636220043
```

### Custom Log Directory

```bash
python cli.py --log-dir my_logs place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
```

---

## Example Output

```
  ╔══════════════════════════════════════════════════════╗
  ║        Binance Futures Testnet  Trading Bot          ║
  ║              USDT-M  ·  Python 3.x                  ║
  ╚══════════════════════════════════════════════════════╝

────────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.01
────────────────────────────────────────────────────────────

────────────────────────────────────────────────────────────
  ORDER RESPONSE DETAILS
────────────────────────────────────────────────────────────
  Order ID   : 4636220043
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Status     : FILLED
  Qty        : 0.010
  Exec Qty   : 0.010
  Avg Price  : 67234.50
  Time InF.  : GTC
  Client ID  : testbot_mkt_001
────────────────────────────────────────────────────────────

  ✅  Order placed successfully  (orderId: 4636220043)
```

---

## Log Files

Logs are written to the `logs/` directory with a timestamped filename:

```
logs/trading_bot_YYYYMMDD_HHMMSS.log
```

The log captures:
- All API requests (DEBUG) — parameters logged (signature omitted)
- All API responses (DEBUG) — full JSON body
- Order lifecycle events (INFO)
- Validation passes/failures (INFO/ERROR)
- Network errors and exceptions (ERROR)

Sample log files are included in `logs/`:

| File | Description |
|---|---|
| `market_order_sample.log` | BUY MARKET order on BTCUSDT — status FILLED |
| `limit_order_sample.log` | SELL LIMIT order on ETHUSDT at $2500 — status NEW |
| `stop_market_order_sample.log` | BUY STOP\_MARKET on BTCUSDT at $70,000 — status NEW |

---

## Validation Rules

| Parameter | Rule |
|---|---|
| `symbol` | Non-empty, alphanumeric, auto-uppercased |
| `side` | Must be `BUY` or `SELL` |
| `type` | Must be `MARKET`, `LIMIT`, `STOP_MARKET`, or `STOP` |
| `quantity` | Float > 0, between 0.001 and 1,000,000 |
| `price` | Required for LIMIT/STOP; float > 0.01 |
| `stop-price` | Required for STOP\_MARKET/STOP; float > 0.01 |

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing API credentials | Prints clear message, exits with code 1 |
| Invalid input parameters | Prints validation error, no API call made |
| Binance API error (e.g. -1121 Invalid symbol) | Logs error code + message, prints ❌ |
| Network timeout / connection refused | Logs `NetworkError`, prints ❌ |
| Non-JSON API response | Logged and surfaced as `BinanceAPIError` |

---

## Assumptions

1. The testnet URL `https://testnet.binancefuture.com` is used for **all** requests — no production API calls are made.
2. Quantity precision is rounded to **3 decimal places**; price to **2 decimal places** — sufficient for most testnet pairs. For production use, per-symbol `LOT_SIZE` and `PRICE_FILTER` rules from `/fapi/v1/exchangeInfo` should be applied.
3. All LIMIT orders default to **GTC** (Good-Till-Cancelled) time-in-force.
4. Credentials are loaded from environment variables or a `.env` file in the working directory.
5. The bot targets USDT-Margined (USDT-M) futures — not COIN-M futures.

---

## Dependencies

| Package | Purpose |
|---|---|
| `requests` | HTTP client for REST API calls |
| `python-dotenv` | Load `.env` credential files |

---

## Requirements

- Python 3.8+
- Binance Futures Testnet account with API credentials
