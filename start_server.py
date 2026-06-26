#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paper_trader.main import app
import uvicorn
uvicorn.run(app, host="127.0.0.1", port=8765, log_level="info")
