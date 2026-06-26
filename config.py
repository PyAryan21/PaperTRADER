import os


class Config:
    DB_PATH: str = os.path.join(os.path.dirname(__file__), "data", "papertrader.db")
    INITIAL_CASH: float = 100000.0
    BASE_INTEREST_RATE: float = 0.04
    MARGIN_RATE: float = 0.06
    MARGIN_REQUIREMENT: float = 0.5
    COMMISSION_RATE: float = 0.001
    MIN_COMMISSION: float = 1.0
    SLIPPAGE: float = 0.001
    DEFAULT_SYMBOLS = [
        "AAPL", "NVDA", "MSFT", "GOOGL", "AMZN", "META", "TSLA", "JPM",
        "V", "WMT", "JNJ", "MA", "PG", "UNH", "HD", "DIS", "BAC", "NFLX",
        "ADBE", "CRM", "AMD", "INTC", "PYPL", "KO", "PEP"
    ]
    TICK_INTERVAL_SECONDS: float = 1.0
    SPEED_MULTIPLIER: float = 60.0
    API_HOST: str = "127.0.0.1"
    API_PORT: int = 8765
