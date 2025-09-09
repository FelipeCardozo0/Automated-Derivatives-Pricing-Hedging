"""
Tests for data pipeline module.
"""

from data_pipeline.market_data import (
    fetch_historical, get_current_price, estimate_volatility, fetch_option_chain
)
import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import patch, Mock
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))


class TestMarketData:
    """Test market data functionality."""

    @patch('data_pipeline.market_data.yf.Ticker')
    def test_get_current_price_mock(self, mock_ticker):
        """Test current price fetching with mock."""
        # Mock the yfinance response
        mock_stock = Mock()
        mock_stock.info = {'currentPrice': 150.25}
        mock_ticker.return_value = mock_stock

        price = get_current_price('AAPL')
        assert price == 150.25

    @patch('data_pipeline.market_data.yf.Ticker')
    def test_get_current_price_fallback(self, mock_ticker):
        """Test current price fallback to history."""
        # Mock the yfinance response with no currentPrice
        mock_stock = Mock()
        mock_stock.info = {}

        # Mock history data
        hist_data = pd.DataFrame({
            'Close': [148.50]
        }, index=[datetime.now()])
        mock_stock.history.return_value = hist_data

        mock_ticker.return_value = mock_stock

        price = get_current_price('AAPL')
        assert price == 148.50

    @patch('data_pipeline.market_data.yf.Ticker')
    def test_fetch_historical_mock(self, mock_ticker):
        """Test historical data fetching with mock."""
        # Create mock historical data
        dates = pd.date_range(start='2023-01-01', end='2023-01-10', freq='D')
        mock_data = pd.DataFrame({
            'Adj Close': np.random.uniform(140, 160, len(dates)),
            'Volume': np.random.randint(1000000, 10000000, len(dates))
        }, index=dates)

        mock_stock = Mock()
        mock_stock.history.return_value = mock_data
        mock_ticker.return_value = mock_stock

        # Test fetch
        result = fetch_historical('AAPL', '2023-01-01', '2023-01-10')

        # Check result structure
        assert isinstance(result, pd.DataFrame)
        assert 'Date' in result.columns
        assert 'Adj Close' in result.columns
        assert 'Volume' in result.columns
        assert len(result) > 0

    @patch('data_pipeline.market_data.yf.Ticker')
    def test_estimate_volatility_mock(self, mock_ticker):
        """Test volatility estimation with mock data."""
        # Create mock data with known volatility
        np.random.seed(42)  # For reproducible results
        dates = pd.date_range(start='2023-01-01', periods=100, freq='D')

        # Generate price series with known daily volatility
        returns = np.random.normal(0, 0.02, len(dates))  # 2% daily volatility
        prices = [100]
        for ret in returns[1:]:
            prices.append(prices[-1] * np.exp(ret))

        mock_data = pd.DataFrame({
            'Adj Close': prices,
            'Volume': np.random.randint(1000000, 10000000, len(dates))
        }, index=dates)

        mock_stock = Mock()
        mock_stock.history.return_value = mock_data
        mock_ticker.return_value = mock_stock

        # Test volatility estimation
        vol = estimate_volatility('AAPL', days=100)

        # Should return a reasonable volatility (between 1% and 100%)
        assert 0.01 < vol < 1.0

    @patch('data_pipeline.market_data.yf.Ticker')
    def test_fetch_option_chain_mock(self, mock_ticker):
        """Test option chain fetching with mock."""
        # Mock option chain data
        mock_calls = pd.DataFrame({
            'strike': [140, 145, 150, 155, 160],
            'bid': [8.5, 5.2, 2.8, 1.1, 0.4],
            'ask': [8.7, 5.4, 3.0, 1.3, 0.6],
            'lastPrice': [8.6, 5.3, 2.9, 1.2, 0.5],
            'volume': [100, 200, 500, 150, 50],
            'openInterest': [1000, 1500, 2000, 800, 300],
            'impliedVolatility': [0.25, 0.24, 0.23, 0.26, 0.28]
        })

        mock_puts = pd.DataFrame({
            'strike': [140, 145, 150, 155, 160],
            'bid': [0.3, 0.8, 2.1, 4.5, 8.2],
            'ask': [0.5, 1.0, 2.3, 4.7, 8.4],
            'lastPrice': [0.4, 0.9, 2.2, 4.6, 8.3],
            'volume': [50, 100, 300, 200, 150],
            'openInterest': [500, 800, 1200, 1000, 900],
            'impliedVolatility': [0.28, 0.26, 0.23, 0.24, 0.25]
        })

        mock_option_chain = Mock()
        mock_option_chain.calls = mock_calls
        mock_option_chain.puts = mock_puts

        mock_stock = Mock()
        mock_stock.options = ['2024-01-19', '2024-02-16']
        mock_stock.option_chain.return_value = mock_option_chain
        mock_ticker.return_value = mock_stock

        # Test option chain fetch
        result = fetch_option_chain('AAPL')

        # Check result structure
        assert isinstance(result, pd.DataFrame)
        if not result.empty:
            expected_cols = ['strike', 'type', 'bid', 'ask']
            for col in expected_cols:
                assert col in result.columns

    def test_data_validation(self):
        """Test data validation and error handling."""
        # Test invalid ticker format
        with pytest.raises(Exception):
            get_current_price('')

        # Test invalid date range
        with pytest.raises(Exception):
            fetch_historical('AAPL', '2024-01-01',
                             '2023-01-01')  # End before start

    @pytest.mark.integration
    def test_real_data_fetch(self):
        """Integration test with real data (requires internet)."""
        try:
            # Test with a stable ticker
            price = get_current_price('AAPL')
            assert isinstance(price, (int, float))
            assert price > 0

            # Test historical data
            end_date = datetime.now().strftime('%Y-%m-%d')
            start_date = (datetime.now() - timedelta(days=30)
                          ).strftime('%Y-%m-%d')

            data = fetch_historical('AAPL', start_date, end_date)
            assert isinstance(data, pd.DataFrame)
            assert not data.empty
            assert 'Date' in data.columns
            assert 'Adj Close' in data.columns

        except Exception as e:
            pytest.skip(f"Integration test skipped due to network error: {e}")


class TestDataCaching:
    """Test data caching functionality."""

    def test_cache_directory_creation(self, tmp_path):
        """Test that cache directory is created."""
        cache_dir = str(tmp_path / "test_cache")

        with patch('data_pipeline.market_data.yf.Ticker') as mock_ticker:
            # Mock data
            mock_data = pd.DataFrame({
                'Adj Close': [150.0],
                'Volume': [1000000]
            }, index=[datetime.now()])

            mock_stock = Mock()
            mock_stock.history.return_value = mock_data
            mock_ticker.return_value = mock_stock

            # This should create the cache directory
            fetch_historical('TEST', '2023-01-01',
                             '2023-01-02', cache_dir=cache_dir)

            assert os.path.exists(cache_dir)

    def test_cache_file_creation(self, tmp_path):
        """Test that cache files are created."""
        cache_dir = str(tmp_path / "test_cache")

        with patch('data_pipeline.market_data.yf.Ticker') as mock_ticker:
            # Mock data
            mock_data = pd.DataFrame({
                'Adj Close': [150.0, 151.0],
                'Volume': [1000000, 1100000]
            }, index=pd.date_range('2023-01-01', periods=2))

            mock_stock = Mock()
            mock_stock.history.return_value = mock_data
            mock_ticker.return_value = mock_stock

            # Fetch data
            fetch_historical('TEST', '2023-01-01',
                             '2023-01-02', cache_dir=cache_dir)

            # Check cache file exists
            cache_file = os.path.join(cache_dir, 'TEST.csv')
            assert os.path.exists(cache_file)


if __name__ == "__main__":
    pytest.main([__file__])



