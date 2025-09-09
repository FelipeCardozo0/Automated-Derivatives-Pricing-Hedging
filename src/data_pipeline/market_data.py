"""
Market data fetching and caching functionality.
"""

import os
import numpy as np
import pandas as pd
import yfinance as yf
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import logging


# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def fetch_historical(
    ticker: str,
    start: str,
    end: str,
    cache_dir: str = "data/historical"
) -> pd.DataFrame:
    """
    Fetch historical stock data with caching.

    Args:
        ticker: Stock ticker symbol
        start: Start date (YYYY-MM-DD)
        end: End date (YYYY-MM-DD)
        cache_dir: Directory to cache data

    Returns:
        DataFrame with Date, Adj Close, Volume columns
    """
    # Ensure cache directory exists
    os.makedirs(cache_dir, exist_ok=True)

    cache_file = os.path.join(cache_dir, f"{ticker.upper()}.csv")

    # Try to load from cache first
    cached_data = None
    if os.path.exists(cache_file):
        try:
            cached_data = pd.read_csv(
                cache_file, index_col=0, parse_dates=True)
            logger.info(f"Loaded cached data for {ticker}")
        except Exception as e:
            logger.warning(f"Failed to load cache for {ticker}: {e}")

    # Convert dates
    start_date = pd.to_datetime(start)
    end_date = pd.to_datetime(end)

    # Check if we need to fetch new data
    need_fetch = True
    if cached_data is not None and not cached_data.empty:
        cache_start = cached_data.index.min()
        cache_end = cached_data.index.max()

        if cache_start <= start_date and cache_end >= end_date:
            need_fetch = False
            logger.info(f"Cache covers requested period for {ticker}")

    if need_fetch:
        try:
            logger.info(f"Fetching data for {ticker} from {start} to {end}")

            # Fetch from yfinance
            stock = yf.Ticker(ticker)

            # Extend date range for better caching
            fetch_start = start_date - timedelta(days=365)  # Get extra year
            fetch_end = end_date + timedelta(days=30)  # Get extra month

            data = stock.history(
                start=fetch_start.strftime('%Y-%m-%d'),
                end=fetch_end.strftime('%Y-%m-%d')
            )

            if data.empty:
                raise ValueError(f"No data found for ticker {ticker}")

            # Select and rename columns
            data = data[['Adj Close', 'Volume']].copy()
            data.index.name = 'Date'

            # Save to cache
            data.to_csv(cache_file)
            logger.info(f"Cached data for {ticker}")

            # Use cached data for consistency
            cached_data = data

        except Exception as e:
            logger.error(f"Failed to fetch data for {ticker}: {e}")
            if cached_data is not None:
                logger.info(f"Using existing cache for {ticker}")
            else:
                raise

    # Filter to requested date range
    filtered_data = cached_data.loc[start_date:end_date].copy()

    if filtered_data.empty:
        raise ValueError(
            f"No data available for {ticker} in range {start} to {end}")

    # Reset index to make Date a column
    filtered_data = filtered_data.reset_index()

    return filtered_data[['Date', 'Adj Close', 'Volume']]


def fetch_option_chain(
    ticker: str,
    date: Optional[str] = None
) -> pd.DataFrame:
    """
    Fetch option chain data.

    Args:
        ticker: Stock ticker symbol
        date: Expiry date to filter (YYYY-MM-DD), None for all

    Returns:
        DataFrame with option data
    """
    try:
        stock = yf.Ticker(ticker)

        # Get available expiry dates
        expiry_dates = stock.options

        if not expiry_dates:
            return pd.DataFrame()

        # Filter by date if specified
        if date:
            target_date = pd.to_datetime(date).strftime('%Y-%m-%d')
            if target_date not in expiry_dates:
                # Find closest date
                dates_dt = pd.to_datetime(expiry_dates)
                target_dt = pd.to_datetime(date)
                closest_idx = (dates_dt - target_dt).abs().argmin()
                expiry_date = expiry_dates[closest_idx]
                logger.info(f"Using closest expiry date: {expiry_date}")
            else:
                expiry_date = target_date
            expiry_dates = [expiry_date]

        # Fetch option data for all relevant expiry dates
        all_options = []

        for expiry in expiry_dates[:5]:  # Limit to first 5 expiry dates
            try:
                option_chain = stock.option_chain(expiry)

                # Process calls
                calls = option_chain.calls.copy()
                calls['type'] = 'call'
                calls['expiry'] = expiry

                # Process puts
                puts = option_chain.puts.copy()
                puts['type'] = 'put'
                puts['expiry'] = expiry

                # Combine
                options = pd.concat([calls, puts], ignore_index=True)
                all_options.append(options)

            except Exception as e:
                logger.warning(
                    f"Failed to fetch options for {ticker} expiry {expiry}: {e}")

        if not all_options:
            return pd.DataFrame()

        # Combine all option data
        result = pd.concat(all_options, ignore_index=True)

        # Select relevant columns
        columns = ['strike', 'expiry', 'type', 'bid', 'ask', 'lastPrice',
                   'volume', 'openInterest', 'impliedVolatility']

        available_columns = [col for col in columns if col in result.columns]
        result = result[available_columns]

        return result

    except Exception as e:
        logger.error(f"Failed to fetch option chain for {ticker}: {e}")
        return pd.DataFrame()


def get_current_price(ticker: str) -> float:
    """
    Get current stock price.

    Args:
        ticker: Stock ticker symbol

    Returns:
        Current price
    """
    try:
        stock = yf.Ticker(ticker)
        info = stock.info

        # Try different price fields
        price_fields = ['currentPrice', 'regularMarketPrice', 'previousClose']

        for field in price_fields:
            if field in info and info[field] is not None:
                return float(info[field])

        # Fallback to recent history
        hist = stock.history(period='1d')
        if not hist.empty:
            return float(hist['Close'].iloc[-1])

        raise ValueError(f"Could not get price for {ticker}")

    except Exception as e:
        logger.error(f"Failed to get current price for {ticker}: {e}")
        raise


def estimate_volatility(
    ticker: str,
    days: int = 252,
    cache_dir: str = "data/historical"
) -> float:
    """
    Estimate historical volatility from recent returns.

    Args:
        ticker: Stock ticker symbol
        days: Number of days to look back
        cache_dir: Cache directory

    Returns:
        Annualized volatility
    """
    try:
        # Get recent data
        end_date = datetime.now().strftime('%Y-%m-%d')
        start_date = (datetime.now() - timedelta(days=days + 30)
                      ).strftime('%Y-%m-%d')

        data = fetch_historical(ticker, start_date, end_date, cache_dir)

        if len(data) < 30:  # Need minimum data points
            logger.warning(
                f"Insufficient data for volatility estimation: {len(data)} points")
            return 0.2  # Default volatility

        # Calculate returns
        prices = data['Adj Close'].values
        returns = np.diff(np.log(prices))

        # Annualized volatility
        volatility = np.std(returns) * np.sqrt(252)

        return max(volatility, 0.01)  # Minimum 1% volatility

    except Exception as e:
        logger.error(f"Failed to estimate volatility for {ticker}: {e}")
        return 0.2  # Default volatility
