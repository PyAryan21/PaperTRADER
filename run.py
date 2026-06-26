#!/usr/bin/env python3
"""Run PaperTrader Pro from the parent directory.

Usage: python run.py
"""
import sys
import os

# Add parent directory to path so paper_trader package is found
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from paper_trader.main import run

if __name__ == "__main__":
    run()
