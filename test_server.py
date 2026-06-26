#!/usr/bin/env python3
import subprocess
import sys
import os
import time
import urllib.request
import json
import signal

server_path = os.path.join(os.path.dirname(__file__), "start_server.py")
proc = subprocess.Popen([sys.executable, server_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(6)

try:
    resp = urllib.request.urlopen("http://127.0.0.1:8765/")
    print(f"HTML page: {resp.status} ({len(resp.read())} bytes)")

    resp = urllib.request.urlopen("http://127.0.0.1:8765/api/market/AAPL")
    data = json.loads(resp.read())
    print(f"AAPL price: ${data['price']}")

    resp = urllib.request.urlopen("http://127.0.0.1:8765/api/portfolio")
    data = json.loads(resp.read())
    print(f"Portfolio equity: ${data['equity']}, cash: ${data['cash']}")

    resp = urllib.request.urlopen("http://127.0.0.1:8765/api/market")
    data = json.loads(resp.read())
    print(f"Market has {len(data['symbols'])} symbols")

    resp = urllib.request.urlopen("http://127.0.0.1:8765/api/analytics")
    data = json.loads(resp.read())
    print(f"Sharpe: {data['sharpe_ratio']}")

    resp = urllib.request.urlopen("http://127.0.0.1:8765/api/strategy/all-signals")
    data = json.loads(resp.read())
    buy = [s for s in data['signals'] if data['signals'][s]['action'] == 'BUY']
    sell = [s for s in data['signals'] if data['signals'][s]['action'] == 'SELL']
    print(f"Strategy signals: {len(buy)} BUY, {len(sell)} SELL")

    print("\nAll tests passed!")
except Exception as e:
    print(f"Test failed: {e}")
finally:
    proc.terminate()
    proc.wait()
