"""
SQLite database storage for simulation results and logs.
"""

import sqlite3
import pandas as pd
from datetime import datetime
from typing import Dict, Any, List, Optional
import json
import logging


logger = logging.getLogger(__name__)


class DatabaseManager:
    """Simple SQLite database manager for derivatives data."""

    def __init__(self, db_path: str = "derivatives.db"):
        """
        Initialize database connection.

        Args:
            db_path: Path to SQLite database file
        """
        self.db_path = db_path
        self._init_tables()

    def _init_tables(self):
        """Initialize database tables."""
        with sqlite3.connect(self.db_path) as conn:
            # Simulation results table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS simulation_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    option_type TEXT NOT NULL,
                    strike REAL NOT NULL,
                    expiry TEXT NOT NULL,
                    start_date TEXT NOT NULL,
                    end_date TEXT NOT NULL,
                    initial_price REAL NOT NULL,
                    final_pnl REAL NOT NULL,
                    option_pnl REAL NOT NULL,
                    hedge_pnl REAL NOT NULL,
                    transaction_costs REAL NOT NULL,
                    rebalancing_freq TEXT NOT NULL,
                    parameters TEXT,  -- JSON string of additional parameters
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Daily simulation data table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS simulation_daily (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    simulation_id INTEGER NOT NULL,
                    date TEXT NOT NULL,
                    stock_price REAL NOT NULL,
                    option_value REAL NOT NULL,
                    hedge_value REAL NOT NULL,
                    cash REAL NOT NULL,
                    total_pnl REAL NOT NULL,
                    delta REAL,
                    gamma REAL,
                    shares_held REAL,
                    FOREIGN KEY (simulation_id) REFERENCES simulation_results (id)
                )
            """)

            # Pricing results table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS pricing_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    ticker TEXT NOT NULL,
                    option_type TEXT NOT NULL,
                    strike REAL NOT NULL,
                    expiry TEXT NOT NULL,
                    spot_price REAL NOT NULL,
                    risk_free_rate REAL NOT NULL,
                    dividend_yield REAL NOT NULL,
                    volatility REAL NOT NULL,
                    time_to_expiry REAL NOT NULL,
                    bs_price REAL,
                    binomial_price REAL,
                    delta REAL,
                    gamma REAL,
                    vega REAL,
                    theta REAL,
                    rho REAL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            conn.commit()

    def save_simulation_result(
        self,
        ticker: str,
        option_type: str,
        strike: float,
        expiry: str,
        start_date: str,
        end_date: str,
        initial_price: float,
        final_pnl: float,
        option_pnl: float,
        hedge_pnl: float,
        transaction_costs: float,
        rebalancing_freq: str,
        parameters: Optional[Dict[str, Any]] = None,
        daily_data: Optional[pd.DataFrame] = None
    ) -> int:
        """
        Save simulation results to database.

        Args:
            ticker: Stock ticker
            option_type: "call" or "put"
            strike: Strike price
            expiry: Expiry date
            start_date: Simulation start date
            end_date: Simulation end date
            initial_price: Initial stock price
            final_pnl: Final total PnL
            option_pnl: Option component PnL
            hedge_pnl: Hedge component PnL
            transaction_costs: Total transaction costs
            rebalancing_freq: Rebalancing frequency
            parameters: Additional parameters
            daily_data: Daily simulation data

        Returns:
            Simulation ID
        """
        timestamp = datetime.now().isoformat()
        parameters_json = json.dumps(parameters) if parameters else None

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Insert main simulation result
            cursor.execute("""
                INSERT INTO simulation_results (
                    timestamp, ticker, option_type, strike, expiry,
                    start_date, end_date, initial_price, final_pnl,
                    option_pnl, hedge_pnl, transaction_costs,
                    rebalancing_freq, parameters
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                timestamp, ticker, option_type, strike, expiry,
                start_date, end_date, initial_price, final_pnl,
                option_pnl, hedge_pnl, transaction_costs,
                rebalancing_freq, parameters_json
            ))

            simulation_id = cursor.lastrowid

            # Insert daily data if provided
            if daily_data is not None and not daily_data.empty:
                daily_records = []
                for _, row in daily_data.iterrows():
                    daily_records.append((
                        simulation_id,
                        row.get('date', '').strftime(
                            '%Y-%m-%d') if hasattr(row.get('date', ''), 'strftime') else str(row.get('date', '')),
                        row.get('stock_price', 0.0),
                        row.get('option_value', 0.0),
                        row.get('hedge_value', 0.0),
                        row.get('cash', 0.0),
                        row.get('total_pnl', 0.0),
                        row.get('delta', None),
                        row.get('gamma', None),
                        row.get('shares_held', 0.0)
                    ))

                cursor.executemany("""
                    INSERT INTO simulation_daily (
                        simulation_id, date, stock_price, option_value,
                        hedge_value, cash, total_pnl, delta, gamma, shares_held
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, daily_records)

            conn.commit()
            logger.info(f"Saved simulation result with ID: {simulation_id}")

        return simulation_id

    def save_pricing_result(
        self,
        ticker: str,
        option_type: str,
        strike: float,
        expiry: str,
        spot_price: float,
        risk_free_rate: float,
        dividend_yield: float,
        volatility: float,
        time_to_expiry: float,
        bs_price: Optional[float] = None,
        binomial_price: Optional[float] = None,
        greeks: Optional[Dict[str, float]] = None
    ) -> int:
        """
        Save pricing results to database.

        Args:
            ticker: Stock ticker
            option_type: "call" or "put"
            strike: Strike price
            expiry: Expiry date
            spot_price: Current stock price
            risk_free_rate: Risk-free rate
            dividend_yield: Dividend yield
            volatility: Volatility
            time_to_expiry: Time to expiry in years
            bs_price: Black-Scholes price
            binomial_price: Binomial tree price
            greeks: Dictionary of Greeks

        Returns:
            Record ID
        """
        timestamp = datetime.now().isoformat()

        # Extract Greeks
        delta = greeks.get('delta') if greeks else None
        gamma = greeks.get('gamma') if greeks else None
        vega = greeks.get('vega') if greeks else None
        theta = greeks.get('theta') if greeks else None
        rho = greeks.get('rho') if greeks else None

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO pricing_results (
                    timestamp, ticker, option_type, strike, expiry,
                    spot_price, risk_free_rate, dividend_yield, volatility,
                    time_to_expiry, bs_price, binomial_price,
                    delta, gamma, vega, theta, rho
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                timestamp, ticker, option_type, strike, expiry,
                spot_price, risk_free_rate, dividend_yield, volatility,
                time_to_expiry, bs_price, binomial_price,
                delta, gamma, vega, theta, rho
            ))

            record_id = cursor.lastrowid
            conn.commit()

        return record_id

    def get_simulation_results(
        self,
        ticker: Optional[str] = None,
        limit: int = 100
    ) -> pd.DataFrame:
        """
        Retrieve simulation results.

        Args:
            ticker: Filter by ticker (optional)
            limit: Maximum number of results

        Returns:
            DataFrame with simulation results
        """
        query = "SELECT * FROM simulation_results"
        params = []

        if ticker:
            query += " WHERE ticker = ?"
            params.append(ticker.upper())

        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        with sqlite3.connect(self.db_path) as conn:
            return pd.read_sql_query(query, conn, params=params)

    def get_simulation_daily_data(self, simulation_id: int) -> pd.DataFrame:
        """
        Get daily data for a specific simulation.

        Args:
            simulation_id: Simulation ID

        Returns:
            DataFrame with daily simulation data
        """
        query = """
            SELECT * FROM simulation_daily 
            WHERE simulation_id = ? 
            ORDER BY date
        """

        with sqlite3.connect(self.db_path) as conn:
            return pd.read_sql_query(query, conn, params=[simulation_id])

    def get_pricing_history(
        self,
        ticker: Optional[str] = None,
        limit: int = 100
    ) -> pd.DataFrame:
        """
        Get pricing history.

        Args:
            ticker: Filter by ticker (optional)
            limit: Maximum number of results

        Returns:
            DataFrame with pricing history
        """
        query = "SELECT * FROM pricing_results"
        params = []

        if ticker:
            query += " WHERE ticker = ?"
            params.append(ticker.upper())

        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        with sqlite3.connect(self.db_path) as conn:
            return pd.read_sql_query(query, conn, params=params)



