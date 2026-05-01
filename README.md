# Binance Futures Testnet Trading Bot

A clean, modular Python trading bot for placing orders on the **Binance USDT-M Futures Testnet**.

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST client (signing, retries, error handling)
│   ├── orders.py          # Order placement logic + response formatting
│   ├── validators.py      # Input validation (all field + cross-field rules)
│   └── logging_config.py  # Structured logging (file + console handlers)
├── cli.py                 # CLI entry point (argparse)
├── logs/                  # Auto-created; one log file per calendar day
├── requirements.txt
└── README.md
```

---

## Setup

### 1. Get Testnet API Credentials

1. Visit [https://testnet.binancefuture.com](https://testnet.binancefuture.com)
2. Log in (GitHub OAuth or email)
3. Go to **API Key** → generate a new key pair
4. Copy your **API Key** and **Secret Key**

### 2. Install Dependencies

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Set Credentials

**Option A — environment variables (recommended):**

```bash
export BINANCE_API_KEY="your_api_key_here"
export BINANCE_API_SECRET="your_api_secret_here"
```

**Option B — pass via CLI flags:**

```bash
python cli.py --api-key YOUR_KEY --api-secret YOUR_SECRET place ...
```

---

## How to Run

### Place a MARKET order

```bash
# BUY 0.001 BTC at market price
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

# SELL 0.01 ETH at market price
python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.01
```

### Place a LIMIT order

```bash
# SELL 0.001 BTC with a limit at 98,000 USDT
python cli.py place --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 98000

# BUY 0.01 ETH with a limit at 3,400 USDT (IOC time-in-force)
python cli.py place --symbol ETHUSDT --side BUY --type LIMIT --quantity 0.01 --price 3400 --time-in-force IOC
```

### Place a STOP_MARKET order *(bonus)*

```bash
# BUY ETHUSDT when price rises above 3,800
python cli.py place --symbol ETHUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 3800
```

### Check account balance

```bash
python cli.py account
```

### List open orders

```bash
python cli.py open-orders
python cli.py open-orders --symbol BTCUSDT
```

### Get raw JSON output

Append `--json` to any command to print the full API response:

```bash
python cli.py place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --json
```

### Adjust log verbosity

```bash
python cli.py --log-level DEBUG place --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

---

## Sample Output

```
────────────────────────────────────────────────────────────
  ORDER REQUEST SUMMARY
────────────────────────────────────────────────────────────
  Symbol     : BTCUSDT
  Side       : BUY
  Type       : MARKET
  Quantity   : 0.001
────────────────────────────────────────────────────────────
  ORDER RESPONSE
────────────────────────────────────────────────────────────
  Order ID     : 4751839203
  Status       : FILLED
  Executed Qty : 0.001
  Avg Price    : 96842.50
────────────────────────────────────────────────────────────
  ✅  Order placed successfully!
```

---

## Assumptions & Design Notes

| Topic | Decision |
|-------|----------|
| **Library** | Pure `requests` — no `python-binance` dependency, keeps the dependency footprint minimal |
| **Precision** | Quantities and prices are handled as `Decimal` internally to avoid float rounding; sent to the API as strings |
| **Retries** | 3 automatic retries with exponential back-off on HTTP 429/5xx |
| **Time sync** | Client fetches server time once on startup and computes a local-clock offset to prevent timestamp rejection |
| **Logging** | One rolling log file per calendar day under `logs/`; DEBUG goes to file, console respects `--log-level` |
| **Symbols** | Normalised to uppercase; only alphabetic characters accepted |
| **Bonus order type** | `STOP_MARKET` — triggers a market order when the price crosses `--stop-price` |

---

## Log Files

Log files are created automatically under `logs/trading_bot_YYYYMMDD.log`.  
A sample log showing a MARKET order, a LIMIT order, a STOP_MARKET order, a validation error, and an account query is included at `logs/trading_bot_20250502.log`.

---

## Requirements

- Python 3.9+
- `requests >= 2.31.0`
- `urllib3 >= 2.0.0`
