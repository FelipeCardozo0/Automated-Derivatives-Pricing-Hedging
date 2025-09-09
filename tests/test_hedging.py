"""
Tests for hedging module.
"""

from hedging.delta_hedge import DeltaHedgeSimulator
import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import patch, Mock
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))


class TestDeltaHedgeSimulator:
    """Test delta hedging simulator."""

    def test_simulator_initialization(self):
        """Test simulator initialization."""
        simulator = DeltaHedgeSimulator(
            ticker="AAPL",
            option_type="call",
            strike=150.0,
            expiry="2024-12-20",
            position="long",
            notional=100.0
        )

        assert simulator.ticker == "AAPL"
        assert simulator.option_type == "call"
        assert simulator.strike == 150.0
        assert simulator.position == "long"
        assert simulator.position_multiplier == 1

    def test_short_position_multiplier(self):
        """Test short position multiplier."""
        simulator = DeltaHedgeSimulator(
            ticker="AAPL",
            option_type="put",
            strike=150.0,
            expiry="2024-12-20",
            position="short",
            notional=100.0
        )

        assert simulator.position_multiplier == -1

    @patch('hedging.delta_hedge.fetch_historical')
    def test_simulation_with_mock_data(self, mock_fetch):
        """Test simulation with mock historical data."""
        # Create mock price data
        dates = pd.date_range(start='2023-01-01', end='2023-01-31', freq='D')
        prices = np.linspace(145, 155, len(dates))  # Trending upward

        mock_data = pd.DataFrame({
            'Date': dates,
            'Adj Close': prices,
            'Volume': [1000000] * len(dates)
        })

        mock_fetch.return_value = mock_data

        # Create simulator
        simulator = DeltaHedgeSimulator(
            ticker="AAPL",
            option_type="call",
            strike=150.0,
            expiry="2023-02-15",  # After simulation period
            position="long",
            notional=100.0,
            transaction_cost_per_share=0.01
        )

        # Run simulation
        results = simulator.run_simulation(
            start_date='2023-01-01',
            end_date='2023-01-31',
            initial_volatility=0.2
        )

        # Check results structure
        assert isinstance(results, pd.DataFrame)
        assert not results.empty

        required_columns = [
            'date', 'stock_price', 'option_value', 'hedge_value',
            'cash', 'total_pnl', 'delta', 'shares_held'
        ]

        for col in required_columns:
            assert col in results.columns

        # Check that simulation ran for all dates
        assert len(results) == len(dates)

    def test_expiry_handling(self):
        """Test handling of option expiry during simulation."""
        # Create mock data that goes past expiry
        dates = pd.date_range(start='2023-01-01', end='2023-02-28', freq='D')
        prices = [150.0] * len(dates)

        mock_data = pd.DataFrame({
            'Date': dates,
            'Adj Close': prices,
            'Volume': [1000000] * len(dates)
        })

        with patch('hedging.delta_hedge.fetch_historical') as mock_fetch:
            mock_fetch.return_value = mock_data

            simulator = DeltaHedgeSimulator(
                ticker="AAPL",
                option_type="call",
                strike=145.0,  # ITM
                expiry="2023-02-15",  # Mid-simulation expiry
                position="long",
                notional=100.0
            )

            results = simulator.run_simulation(
                start_date='2023-01-01',
                end_date='2023-02-28',
                initial_volatility=0.2
            )

            # Find expiry date in results
            expiry_idx = results[results['date'] >=
                                 pd.to_datetime('2023-02-15')].index

            if len(expiry_idx) > 0:
                # After expiry, option value should be intrinsic value
                post_expiry = results.loc[expiry_idx[0]:]

                for _, row in post_expiry.iterrows():
                    expected_intrinsic = max(row['stock_price'] - 145.0, 0)
                    assert abs(row['option_value'] - expected_intrinsic) < 1e-6

    def test_summary_statistics(self):
        """Test summary statistics calculation."""
        # Create simple mock data
        dates = pd.date_range(start='2023-01-01', end='2023-01-10', freq='D')
        mock_data = pd.DataFrame({
            'Date': dates,
            'Adj Close': [150.0] * len(dates),
            'Volume': [1000000] * len(dates)
        })

        with patch('hedging.delta_hedge.fetch_historical') as mock_fetch:
            mock_fetch.return_value = mock_data

            simulator = DeltaHedgeSimulator(
                ticker="AAPL",
                option_type="call",
                strike=150.0,
                expiry="2023-02-15",
                position="long",
                notional=100.0
            )

            # Run simulation
            simulator.run_simulation(
                start_date='2023-01-01',
                end_date='2023-01-10',
                initial_volatility=0.2
            )

            # Get summary stats
            stats = simulator.get_summary_stats()

            # Check required statistics
            required_stats = [
                'final_pnl', 'option_pnl', 'hedge_pnl', 'transaction_costs',
                'max_pnl', 'min_pnl', 'pnl_volatility', 'number_of_trades'
            ]

            for stat in required_stats:
                assert stat in stats
                assert isinstance(stats[stat], (int, float))

    def test_no_rebalancing_scenario(self):
        """Test scenario with no rebalancing (constant price)."""
        # Constant price should result in minimal trading
        dates = pd.date_range(start='2023-01-01', end='2023-01-05', freq='D')
        mock_data = pd.DataFrame({
            'Date': dates,
            'Adj Close': [150.0] * len(dates),  # Constant price
            'Volume': [1000000] * len(dates)
        })

        with patch('hedging.delta_hedge.fetch_historical') as mock_fetch:
            mock_fetch.return_value = mock_data

            simulator = DeltaHedgeSimulator(
                ticker="AAPL",
                option_type="call",
                strike=150.0,
                expiry="2023-02-15",
                position="long",
                notional=100.0,
                transaction_cost_per_share=0.01
            )

            results = simulator.run_simulation(
                start_date='2023-01-01',
                end_date='2023-01-05',
                initial_volatility=0.2
            )

            # With constant price, there should be minimal rebalancing
            shares_changes = results['shares_held'].diff().abs()
            significant_changes = (shares_changes > 1e-6).sum()

            # Should have initial trade and minimal rebalancing
            assert significant_changes <= 2

    def test_invalid_expiry_date(self):
        """Test error handling for invalid expiry date."""
        dates = pd.date_range(start='2023-01-01', end='2023-01-10', freq='D')
        mock_data = pd.DataFrame({
            'Date': dates,
            'Adj Close': [150.0] * len(dates),
            'Volume': [1000000] * len(dates)
        })

        with patch('hedging.delta_hedge.fetch_historical') as mock_fetch:
            mock_fetch.return_value = mock_data

            simulator = DeltaHedgeSimulator(
                ticker="AAPL",
                option_type="call",
                strike=150.0,
                expiry="2022-12-31",  # Expiry before start date
                position="long",
                notional=100.0
            )

            # Should raise error for invalid expiry
            with pytest.raises(ValueError):
                simulator.run_simulation(
                    start_date='2023-01-01',
                    end_date='2023-01-10',
                    initial_volatility=0.2
                )

    def test_empty_data_handling(self):
        """Test error handling for empty data."""
        with patch('hedging.delta_hedge.fetch_historical') as mock_fetch:
            mock_fetch.return_value = pd.DataFrame()  # Empty DataFrame

            simulator = DeltaHedgeSimulator(
                ticker="INVALID",
                option_type="call",
                strike=150.0,
                expiry="2023-02-15",
                position="long",
                notional=100.0
            )

            # Should raise error for empty data
            with pytest.raises(ValueError):
                simulator.run_simulation(
                    start_date='2023-01-01',
                    end_date='2023-01-10',
                    initial_volatility=0.2
                )

    def test_transaction_cost_calculation(self):
        """Test transaction cost calculation."""
        # Create data with price movement to force rebalancing
        dates = pd.date_range(start='2023-01-01', end='2023-01-05', freq='D')
        prices = [145, 150, 155, 160, 165]  # Trending up

        mock_data = pd.DataFrame({
            'Date': dates,
            'Adj Close': prices,
            'Volume': [1000000] * len(dates)
        })

        with patch('hedging.delta_hedge.fetch_historical') as mock_fetch:
            mock_fetch.return_value = mock_data

            # High transaction cost to make it visible
            simulator = DeltaHedgeSimulator(
                ticker="AAPL",
                option_type="call",
                strike=150.0,
                expiry="2023-02-15",
                position="long",
                notional=100.0,
                transaction_cost_per_share=1.0  # $1 per share
            )

            results = simulator.run_simulation(
                start_date='2023-01-01',
                end_date='2023-01-05',
                initial_volatility=0.2
            )

            # Transaction costs should be accumulated
            final_costs = results['transaction_costs'].iloc[-1]
            assert final_costs > 0

            # Should be related to number of shares traded
            stats = simulator.get_summary_stats()
            assert stats['transaction_costs'] == final_costs


class TestHedgingMath:
    """Test mathematical aspects of hedging."""

    def test_delta_calculation_consistency(self):
        """Test that delta calculations are consistent."""
        # This test would verify that the delta used in hedging
        # matches the theoretical delta from Black-Scholes
        pass  # Implementation would require access to internal calculations

    def test_pnl_components_sum(self):
        """Test that P&L components sum correctly."""
        dates = pd.date_range(start='2023-01-01', end='2023-01-05', freq='D')
        mock_data = pd.DataFrame({
            'Date': dates,
            'Adj Close': [150.0, 152.0, 148.0, 151.0, 149.0],
            'Volume': [1000000] * len(dates)
        })

        with patch('hedging.delta_hedge.fetch_historical') as mock_fetch:
            mock_fetch.return_value = mock_data

            simulator = DeltaHedgeSimulator(
                ticker="AAPL",
                option_type="call",
                strike=150.0,
                expiry="2023-02-15",
                position="long",
                notional=100.0
            )

            results = simulator.run_simulation(
                start_date='2023-01-01',
                end_date='2023-01-05',
                initial_volatility=0.2
            )

            # For each row, check that components make sense
            for _, row in results.iterrows():
                # Total portfolio value should be sum of components
                portfolio_value = (
                    row['option_position_value'] +
                    row['hedge_value'] +
                    row['cash']
                )

                # Should match total P&L calculation (within numerical precision)
                assert abs(portfolio_value - row['total_pnl']) < 1e-6


if __name__ == "__main__":
    pytest.main([__file__])



