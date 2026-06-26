import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from datetime import datetime
from .config import Config

Base = declarative_base()


class User(Base):
    __tablename__ = "users"
    id = sa.Column(sa.Integer, primary_key=True, autoincrement=True)
    username = sa.Column(sa.String, default="trader")
    created_at = sa.Column(sa.DateTime, default=datetime.utcnow)


class Portfolio(Base):
    __tablename__ = "portfolios"
    id = sa.Column(sa.Integer, primary_key=True, autoincrement=True)
    user_id = sa.Column(sa.Integer, sa.ForeignKey("users.id"), default=1)
    cash = sa.Column(sa.Float, default=Config.INITIAL_CASH)
    equity_value = sa.Column(sa.Float, default=Config.INITIAL_CASH)
    total_pnl = sa.Column(sa.Float, default=0.0)
    realized_pnl = sa.Column(sa.Float, default=0.0)
    last_updated = sa.Column(sa.DateTime, default=datetime.utcnow)


class Position(Base):
    __tablename__ = "positions"
    id = sa.Column(sa.Integer, primary_key=True, autoincrement=True)
    portfolio_id = sa.Column(sa.Integer, sa.ForeignKey("portfolios.id"), default=1)
    symbol = sa.Column(sa.String, index=True)
    quantity = sa.Column(sa.Float, default=0.0)
    avg_entry_price = sa.Column(sa.Float, default=0.0)
    current_price = sa.Column(sa.Float, default=0.0)
    unrealized_pnl = sa.Column(sa.Float, default=0.0)
    realized_pnl = sa.Column(sa.Float, default=0.0)
    last_updated = sa.Column(sa.DateTime, default=datetime.utcnow)


class Order(Base):
    __tablename__ = "orders"
    id = sa.Column(sa.Integer, primary_key=True, autoincrement=True)
    portfolio_id = sa.Column(sa.Integer, sa.ForeignKey("portfolios.id"), default=1)
    symbol = sa.Column(sa.String, index=True)
    order_type = sa.Column(sa.String)
    side = sa.Column(sa.String)
    quantity = sa.Column(sa.Float)
    filled_quantity = sa.Column(sa.Float, default=0.0)
    price = sa.Column(sa.Float, nullable=True)
    stop_price = sa.Column(sa.Float, nullable=True)
    trail_percent = sa.Column(sa.Float, nullable=True)
    oco_group = sa.Column(sa.String, nullable=True)
    bracket_parent_id = sa.Column(sa.Integer, nullable=True)
    time_in_force = sa.Column(sa.String, default="GTC")
    status = sa.Column(sa.String, default="OPEN")
    created_at = sa.Column(sa.DateTime, default=datetime.utcnow)
    filled_at = sa.Column(sa.DateTime, nullable=True)
    avg_fill_price = sa.Column(sa.Float, nullable=True)
    commission = sa.Column(sa.Float, default=0.0)
    reason = sa.Column(sa.String, nullable=True)


class Trade(Base):
    __tablename__ = "trades"
    id = sa.Column(sa.Integer, primary_key=True, autoincrement=True)
    portfolio_id = sa.Column(sa.Integer, sa.ForeignKey("portfolios.id"), default=1)
    symbol = sa.Column(sa.String, index=True)
    side = sa.Column(sa.String)
    quantity = sa.Column(sa.Float)
    price = sa.Column(sa.Float)
    commission = sa.Column(sa.Float, default=0.0)
    pnl = sa.Column(sa.Float, default=0.0)
    order_id = sa.Column(sa.Integer, nullable=True)
    created_at = sa.Column(sa.DateTime, default=datetime.utcnow)


class PriceHistory(Base):
    __tablename__ = "price_history"
    id = sa.Column(sa.Integer, primary_key=True, autoincrement=True)
    symbol = sa.Column(sa.String, index=True)
    timestamp = sa.Column(sa.DateTime)
    open = sa.Column(sa.Float)
    high = sa.Column(sa.Float)
    low = sa.Column(sa.Float)
    close = sa.Column(sa.Float)
    volume = sa.Column(sa.Integer)
    vwap = sa.Column(sa.Float, nullable=True)


class EquityHistory(Base):
    __tablename__ = "equity_history"
    id = sa.Column(sa.Integer, primary_key=True, autoincrement=True)
    portfolio_id = sa.Column(sa.Integer, sa.ForeignKey("portfolios.id"), default=1)
    timestamp = sa.Column(sa.DateTime)
    equity = sa.Column(sa.Float)
    cash = sa.Column(sa.Float)
    drawdown = sa.Column(sa.Float, default=0.0)


engine = create_async_engine(f"sqlite+aiosqlite:///{Config.DB_PATH}", echo=False)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_session() as session:
        result = await session.execute(sa.select(User).where(User.id == 1))
        if not result.scalar_one_or_none():
            session.add(User(id=1, username="trader"))
            session.add(Portfolio(id=1, user_id=1))
            await session.commit()
