"""
Tests for backtesting module.
"""

from db.storage import DatabaseManager
from backtest.backtester import HedgeBacktester
import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import patch, Mock
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))


class TestHedgeBacktester:
    """Test hedge backtester."""

    def test_backtester_initialization(self):
        """Test backtester initialization."""
        backtester = HedgeBacktester()
        assert backtester.db_manager is not None

        # Test with custom database manager
        db = DatabaseManager(":memory:")
        backtester = HedgeBacktester(db)
        assert backtester.db_manager == db

    @patch('backtest.backtester.DeltaHedgeSimulator')
    def test_run_backtest_basic(self, mock_simulator_class):
        """Test basic backtest execution."""
        # Mock simulator and its methods
        mock_simulator = Mock()
        mock_results = pd.DataFrame({
            'date': pd.date_range('2023-01-01', periods=5),
            'stock_price': [150, 151, 152, 153, 154],
            'total_pnl': [0, 10, 20, 15, 25],
            'option_pnl': [0, 5, 10, 8, 12],
            'hedge_pnl': [0, 5, 10, 7, 13],
            'transaction_costs': [1, 2, 3, 4, 5]
        })

        mock_summary = {
            'final_pnl': 25.0,
            'option_pnl': 12.0,
            'hedge_pnl': 13.0,
            'transaction_costs': 5.0,
            'max_pnl': 25.0,
            'min_pnl': 0.0,
            'number_of_trades': 4
        }

        mock_simulator.run_simulation.return_value = mock_results
        mock_simulator.get_summary_stats.return_value = mock_summary
        mock_simulator_class.return_value = mock_simulator

        # Create backtester with in-memory database
        db = DatabaseManager(":memory:")
        backtester = HedgeBacktester(db)

        # Run backtest
        result = backtester.run_backtest(
            ticker="AAPL",
            option_type="call",
            strike=150.0,
            expiry="2023-02-15",
            position="long",
            start_date="2023-01-01",
            end_date="2023-01-05",
            save_to_db=False
        )

        # Check result structure
        assert isinstance(result, dict)
        assert 'simulator' in result
        assert 'daily_results' in result
        assert 'summary_stats' in result
        assert 'parameters' in result

        # Check that simulator was called correctly
        mock_simulator_class.assert_called_once()
        mock_simulator.run_simulation.assert_called_once()
        mock_simulator.get_summary_stats.assert_called_once()

    @patch('backtest.backtester.DeltaHedgeSimulator')
    def test_run_backtest_with_database_save(self, mock_simulator_class):
        """Test backtest with database saving."""
        # Mock simulator
        mock_simulator = Mock()
        mock_results = pd.DataFrame({
            'date': pd.date_range('2023-01-01', periods=3),
            'stock_price': [150, 151, 152],
            'total_pnl': [0, 10, 20],
            'option_pnl': [0, 5, 10],
            'hedge_pnl': [0, 5, 10],
            'transaction_costs': [1, 2, 3]
        })

        mock_summary = {
            'final_pnl': 20.0,
            'option_pnl': 10.0,
            'hedge_pnl': 10.0,
            'transaction_costs': 3.0
        }

        mock_simulator.run_simulation.return_value = mock_results
        mock_simulator.get_summary_stats.return_value = mock_summary
        mock_simulator_class.return_value = mock_simulator

        # Create backtester with in-memory database
        db = DatabaseManager(":memory:")
        backtester = HedgeBacktester(db)

        # Run backtest with database saving
        result = backtester.run_backtest(
            ticker="AAPL",
            option_type="call",
            strike=150.0,
            expiry="2023-02-15",
            position="long",
            start_date="2023-01-01",
            end_date="2023-01-03",
            save_to_db=True
        )

        # Check that simulation was saved
        assert 'simulation_id' in result
        assert isinstance(result['simulation_id'], int)

        # Verify data was saved to database
        saved_results = db.get_simulation_results(limit=1)
        assert len(saved_results) == 1
        assert saved_results.iloc[0]['ticker'] == 'AAPL'

    @patch('backtest.backtester.DeltaHedgeSimulator')
    def test_parameter_sweep(self, mock_simulator_class):
        """Test parameter sweep across multiple strikes."""
        # Mock simulator for different strikes
        def mock_simulator_side_effect(*args, **kwargs):
            simulator = Mock()

            # Different results based on strike price
            strike = kwargs.get('strike', 150)

            mock_results = pd.DataFrame({
                'date': pd.date_range('2023-01-01', periods=3),
                'stock_price': [150, 151, 152],
                'total_pnl': [0, 10, strike - 140],  # Strike-dependent P&L
            })

            mock_summary = {
                'final_pnl': strike - 140,
                'option_pnl': (strike - 140) * 0.6,
                'hedge_pnl': (strike - 140) * 0.4,
                'transaction_costs': 2.0,
                'max_pnl': strike - 140,
                'min_pnl': 0.0,
                'number_of_trades': 2
            }

            simulator.run_simulation.return_value = mock_results
            simulator.get_summary_stats.return_value = mock_summary

            return simulator

        mock_simulator_class.side_effect = mock_simulator_side_effect

        # Create backtester
        db = DatabaseManager(":memory:")
        backtester = HedgeBacktester(db)

        # Run parameter sweep
        strikes = [145, 150, 155]
        results = backtester.run_parameter_sweep(
            ticker="AAPL",
            option_type="call",
            strikes=strikes,
            expiry="2023-02-15",
            position="long",
            start_date="2023-01-01",
            end_date="2023-01-03",
            save_to_db=False
        )

        # Check results
        assert isinstance(results, pd.DataFrame)
        assert len(results) == len(strikes)
        assert 'strike' in results.columns
        assert 'final_pnl' in results.columns

        # Check that strikes are correct
        assert list(results['strike']) == strikes

        # Check that P&L varies with strike (based on our mock)
        assert results['final_pnl'].iloc[0] != results['final_pnl'].iloc[1]

    @patch('backtest.backtester.DeltaHedgeSimulator')
    def test_parameter_sweep_with_errors(self, mock_simulator_class):
        """Test parameter sweep error handling."""
        def mock_simulator_side_effect(*args, **kwargs):
            simulator = Mock()
            strike = kwargs.get('strike', 150)

            if strike == 150:
                # Simulate error for middle strike
                simulator.run_simulation.side_effect = Exception(
                    "Simulation failed")
            else:
                # Normal simulation
                mock_results = pd.DataFrame({
                    'date': pd.date_range('2023-01-01', periods=2),
                    'stock_price': [150, 151],
                    'total_pnl': [0, 10],
                })

                mock_summary = {
                    'final_pnl': 10.0,
                    'option_pnl': 6.0,
                    'hedge_pnl': 4.0,
                    'transaction_costs': 1.0,
                    'number_of_trades': 1
                }

                simulator.run_simulation.return_value = mock_results
                simulator.get_summary_stats.return_value = mock_summary

            return simulator

        mock_simulator_class.side_effect = mock_simulator_side_effect

        # Create backtester
        db = DatabaseManager(":memory:")
        backtester = HedgeBacktester(db)

        # Run parameter sweep with one failing case
        strikes = [145, 150, 155]
        results = backtester.run_parameter_sweep(
            ticker="AAPL",
            option_type="call",
            strikes=strikes,
            expiry="2023-02-15",
            position="long",
            start_date="2023-01-01",
            end_date="2023-01-02",
            save_to_db=False
        )

        # Check that all strikes are included
        assert len(results) == len(strikes)

        # Check that failed case has NaN values
        failed_row = results[results['strike'] == 150].iloc[0]
        assert pd.isna(failed_row['final_pnl'])

        # Check that successful cases have valid values
        success_rows = results[results['strike'] != 150]
        assert not success_rows['final_pnl'].isna().any()

    def test_backtester_parameter_validation(self):
        """Test parameter validation."""
        backtester = HedgeBacktester()

        # Test with invalid date range
        with pytest.raises(Exception):
            backtester.run_backtest(
                ticker="AAPL",
                option_type="call",
                strike=150.0,
                expiry="2023-02-15",
                position="long",
                start_date="2023-01-10",  # Start after end
                end_date="2023-01-05",
                save_to_db=False
            )


class TestBacktesterIntegration:
    """Integration tests for backtester."""

    @pytest.mark.integration
    def test_end_to_end_backtest(self):
        """End-to-end test with minimal mocking."""
        # This test would run a real backtest with mocked data
        # but real pricing and hedging logic
        pass  # Placeholder for integration test

    def test_database_integration(self):
        """Test database integration."""
        # Create in-memory database
        db = DatabaseManager(":memory:")
        backtester = HedgeBacktester(db)

        # Verify database tables exist
        with db._get_connection() if hasattr(db, '_get_connection') else db.db_path as conn:
            # This would test actual database operations
            pass  # Placeholder for database integration test


if __name__ == "__main__":
    pytest.main([__file__])



