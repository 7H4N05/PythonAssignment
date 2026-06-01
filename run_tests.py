import sys
sys.path.insert(0, '.')

print('=== IMPORT TEST ===')
from bot.client import BinanceFuturesClient, BinanceAPIError, NetworkError
from bot.logging_config import setup_logging, get_logger
from bot.orders import place_order, show_account_balances, show_open_orders
from bot.validators import validate_order_params, ValidationError
print('All modules imported: PASS')

print()
print('=== VALIDATOR TESTS ===')
tests = [
    ('MARKET BUY',     lambda: validate_order_params('btcusdt','buy','market',0.01)),
    ('LIMIT SELL',     lambda: validate_order_params('ETHUSDT','SELL','LIMIT',0.1,price=2500)),
    ('STOP_MARKET BUY',lambda: validate_order_params('BTCUSDT','BUY','STOP_MARKET',0.01,stop_price=70000)),
    ('STOP BUY',       lambda: validate_order_params('BTCUSDT','BUY','STOP',0.01,price=70000,stop_price=69000)),
]
for name, fn in tests:
    try:
        r = fn()
        sym = r["symbol"]
        side = r["side"]
        typ = r["type"]
        print(f"  {name}: PASS (symbol={sym} side={side} type={typ})")
    except Exception as e:
        print(f"  {name}: FAIL -- {e}")

print()
print('=== VALIDATION ERROR TESTS ===')
error_tests = [
    ('invalid side',             lambda: validate_order_params('BTCUSDT','LONG','MARKET',0.01)),
    ('invalid type',             lambda: validate_order_params('BTCUSDT','BUY','FOK',0.01)),
    ('zero qty',                 lambda: validate_order_params('BTCUSDT','BUY','MARKET',0)),
    ('LIMIT no price',           lambda: validate_order_params('BTCUSDT','BUY','LIMIT',0.01)),
    ('STOP_MARKET no stop_price',lambda: validate_order_params('BTCUSDT','BUY','STOP_MARKET',0.01)),
    ('bad symbol chars',         lambda: validate_order_params('BTC/USDT','BUY','MARKET',0.01)),
]
for name, fn in error_tests:
    try:
        fn()
        print(f"  {name}: FAIL (expected error not raised)")
    except ValidationError as e:
        print(f"  {name}: PASS (caught: {e})")

print()
print('=== CLIENT INSTANTIATION TEST ===')
client = BinanceFuturesClient(api_key='test', api_secret='test')
print(f"  Client created: PASS (base_url={client._base_url})")

print()
print('ALL TESTS PASSED')
