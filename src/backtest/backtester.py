"""
Backtesting wrapper for hedging simulations.
"""

import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, Any, List
import logging

from hedging.delta_hedge import DeltaHedgeSimulator
from db.storage import DatabaseManager


logger = logging.getLogger(__name__)


class HedgeBacktester:
    """Wrapper for running hedging backtests over historical periods."""

    def __init__(self, db_manager: DatabaseManager = None):
        """
        Initialize backtester.

        Args:
            db_manager: Database manager for storing results
        """
        self.db_manager = db_manager or DatabaseManager()

    def run_backtest(
        self,
        ticker: str,
        option_type: str,
        strike: float,
        expiry: str,
        position: str,
        start_date: str,
        end_date: str,
        notional: float = 100.0,
        risk_free_rate: float = 0.02,
        dividend_yield: float = 0.0,
        transaction_cost_per_share: float = 0.01,
        rebalancing_freq: str = "1D",
        initial_volatility: float = 0.2,
        save_to_db: bool = True
    ) -> Dict[str, Any]:
        """
        Run a complete hedging backtest.

        Args:
            ticker: Stock ticker
            option_type: "call" or "put"
            strike: Strike price
            expiry: Expiry date
            position: "long" or "short"
            start_date: Start date
            end_date: End date
            notional: Notional amount
            risk_free_rate: Risk-free rate
            dividend_yield: Dividend yield
            transaction_cost_per_share: Transaction cost per share
            rebalancing_freq: Rebalancing frequency
            initial_volatility: Initial volatility estimate
            save_to_db: Whether to save results to database

        Returns:
            Dictionary with backtest results and summary
        """
        logger.info(
            f"Starting backtest for {ticker} {option_type} {strike} expiry {expiry}")

        # Create simulator
        simulator = DeltaHedgeSimulator(
            ticker=ticker,
            option_type=option_type,
            strike=strike,
            expiry=expiry,
            position=position,
            notional=notional,
            risk_free_rate=risk_free_rate,
            dividend_yield=dividend_yield,
            transaction_cost_per_share=transaction_cost_per_share,
            rebalancing_freq=rebalancing_freq
        )

        # Run simulation
        try:
            daily_results = simulator.run_simulation(
                start_date=start_date,
                end_date=end_date,
                initial_volatility=initial_volatility
            )
        except Exception as e:
            logger.error(f"Simulation failed: {e}")
            raise

        # Get summary statistics
        summary_stats = simulator.get_summary_stats()

        # Prepare results
        results = {
            'simulator': simulator,
            'daily_results': daily_results,
            'summary_stats': summary_stats,
            'parameters': {
                'ticker': ticker,
                'option_type': option_type,
                'strike': strike,
                'expiry': expiry,
                'position': position,
                'start_date': start_date,
                'end_date': end_date,
                'notional': notional,
                'risk_free_rate': risk_free_rate,
                'dividend_yield': dividend_yield,
                'transaction_cost_per_share': transaction_cost_per_share,
                'rebalancing_freq': rebalancing_freq,
                'initial_volatility': initial_volatility
            }
        }

        # Save to database if requested
        if save_to_db and not daily_results.empty:
            try:
                initial_price = daily_results['stock_price'].iloc[0]

                simulation_id = self.db_manager.save_simulation_result(
                    ticker=ticker,
                    option_type=option_type,
                    strike=strike,
                    expiry=expiry,
                    start_date=start_date,
                    end_date=end_date,
                    initial_price=initial_price,
                    final_pnl=summary_stats.get('final_pnl', 0.0),
                    option_pnl=summary_stats.get('option_pnl', 0.0),
                    hedge_pnl=summary_stats.get('hedge_pnl', 0.0),
                    transaction_costs=summary_stats.get(
                        'transaction_costs', 0.0),
                    rebalancing_freq=rebalancing_freq,
                    parameters=results['parameters'],
                    daily_data=daily_results
                )

                results['simulation_id'] = simulation_id
                logger.info(f"Saved backtest results with ID: {simulation_id}")

            except Exception as e:
                logger.warning(f"Failed to save results to database: {e}")

        return results

    def run_parameter_sweep(
        self,
        ticker: str,
        option_type: str,
        strikes: List[float],
        expiry: str,
        position: str,
        start_date: str,
        end_date: str,
        **kwargs
    ) -> pd.DataFrame:
        """
        Run backtests across multiple strike prices.

        Args:
            ticker: Stock ticker
            option_type: "call" or "put"
            strikes: List of strike prices to test
            expiry: Expiry date
            position: "long" or "short"
            start_date: Start date
            end_date: End date
            **kwargs: Additional parameters for backtest

        Returns:
            DataFrame with results for each strike
        """
        results = []

        for strike in strikes:
            try:
                logger.info(f"Running backtest for strike {strike}")

                result = self.run_backtest(
                    ticker=ticker,
                    option_type=option_type,
                    strike=strike,
                    expiry=expiry,
                    position=position,
                    start_date=start_date,
                    end_date=end_date,
                    **kwargs
                )

                # Extract key metrics
                summary = result['summary_stats']
                row = {
                    'strike': strike,
                    'final_pnl': summary.get('final_pnl', 0.0),
                    'option_pnl': summary.get('option_pnl', 0.0),
                    'hedge_pnl': summary.get('hedge_pnl', 0.0),
                    'transaction_costs': summary.get('transaction_costs', 0.0),
                    'max_pnl': summary.get('max_pnl', 0.0),
                    'min_pnl': summary.get('min_pnl', 0.0),
                    'pnl_volatility': summary.get('pnl_volatility', 0.0),
                    'sharpe_ratio': summary.get('sharpe_ratio', 0.0),
                    'max_drawdown': summary.get('max_drawdown', 0.0),
                    'number_of_trades': summary.get('number_of_trades', 0)
                }

                results.append(row)

            except Exception as e:
                logger.error(f"Failed backtest for strike {strike}: {e}")
                # Add row with NaN values
                results.append({
                    'strike': strike,
                    'final_pnl': float('nan'),
                    'option_pnl': float('nan'),
                    'hedge_pnl': float('nan'),
                    'transaction_costs': float('nan'),
                    'max_pnl': float('nan'),
                    'min_pnl': float('nan'),
                    'pnl_volatility': float('nan'),
                    'sharpe_ratio': float('nan'),
                    'max_drawdown': float('nan'),
                    'number_of_trades': 0
                })

        return pd.DataFrame(results)
