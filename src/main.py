"""
Main CLI interface for the derivatives automation system.
"""

from .db.storage import DatabaseManager
from .backtest.backtester import HedgeBacktester
from .data_pipeline.market_data import get_current_price, estimate_volatility
from .pricing.binomial_tree import binomial_price
from .pricing.black_scholes import bs_price, bs_greeks
import argparse
import sys
import logging
from datetime import datetime, timedelta
from typing import Optional

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our modules


def run_demo():
    """Run a simple pricing demo."""
    print("=== Derivatives Pricing Demo ===")

    # Demo parameters
    ticker = "AAPL"
    option_type = "call"
    strike = 150.0
    expiry = "2024-12-20"
    risk_free_rate = 0.02
    dividend_yield = 0.0

    try:
        # Get current stock price
        current_price = get_current_price(ticker)
        print(f"\nCurrent {ticker} price: ${current_price:.2f}")

        # Estimate volatility
        volatility = estimate_volatility(ticker, days=252)
        print(f"Estimated volatility: {volatility:.1%}")

        # Calculate time to expiry
        expiry_date = datetime.strptime(expiry, '%Y-%m-%d')
        current_date = datetime.now()
        time_to_expiry = max((expiry_date - current_date).days / 365.25, 1/365)

        print(f"Time to expiry: {time_to_expiry:.3f} years")

        # Black-Scholes pricing
        bs_option_price = bs_price(
            option_type, current_price, strike, risk_free_rate,
            dividend_yield, volatility, time_to_expiry
        )

        greeks = bs_greeks(
            option_type, current_price, strike, risk_free_rate,
            dividend_yield, volatility, time_to_expiry
        )

        print(f"\n=== Black-Scholes Results ===")
        print(f"Option Price: ${bs_option_price:.2f}")
        print(f"Delta: {greeks['delta']:.4f}")
        print(f"Gamma: {greeks['gamma']:.4f}")
        print(f"Vega: {greeks['vega']:.2f}")
        print(f"Theta: ${greeks['theta']:.2f}")
        print(f"Rho: {greeks['rho']:.2f}")

        # Binomial tree pricing
        binomial_option_price = binomial_price(
            option_type, current_price, strike, risk_free_rate,
            dividend_yield, volatility, time_to_expiry, N=100
        )

        print(f"\n=== Binomial Tree Results ===")
        print(f"Option Price: ${binomial_option_price:.2f}")
        print(
            f"Difference from BS: ${binomial_option_price - bs_option_price:.2f}")

        # Save to database
        db = DatabaseManager()
        record_id = db.save_pricing_result(
            ticker=ticker,
            option_type=option_type,
            strike=strike,
            expiry=expiry,
            spot_price=current_price,
            risk_free_rate=risk_free_rate,
            dividend_yield=dividend_yield,
            volatility=volatility,
            time_to_expiry=time_to_expiry,
            bs_price=bs_option_price,
            binomial_price=binomial_option_price,
            greeks=greeks
        )

        print(f"\nResults saved to database (ID: {record_id})")

    except Exception as e:
        logger.error(f"Demo failed: {e}")
        print(f"Error: {e}")
        return False

    return True


def run_hedge_simulation(
    ticker: str,
    start_date: str,
    end_date: str,
    strike: float,
    expiry: str,
    option_type: str = "call",
    position: str = "long",
    notional: float = 100.0,
    risk_free_rate: float = 0.02,
    dividend_yield: float = 0.0,
    transaction_cost: float = 0.01,
    volatility: Optional[float] = None
):
    """Run a delta hedging simulation."""
    print(f"=== Delta Hedging Simulation ===")
    print(f"Ticker: {ticker}")
    print(f"Option: {position} {option_type} strike ${strike} expiry {expiry}")
    print(f"Period: {start_date} to {end_date}")
    print(f"Notional: {notional} shares")

    try:
        # Estimate volatility if not provided
        if volatility is None:
            volatility = estimate_volatility(ticker)
            print(f"Estimated volatility: {volatility:.1%}")

        # Run backtest
        backtester = HedgeBacktester()

        results = backtester.run_backtest(
            ticker=ticker,
            option_type=option_type,
            strike=strike,
            expiry=expiry,
            position=position,
            start_date=start_date,
            end_date=end_date,
            notional=notional,
            risk_free_rate=risk_free_rate,
            dividend_yield=dividend_yield,
            transaction_cost_per_share=transaction_cost,
            initial_volatility=volatility,
            save_to_db=True
        )

        # Print results
        summary = results['summary_stats']

        print(f"\n=== Simulation Results ===")
        print(f"Final P&L: ${summary.get('final_pnl', 0):.2f}")
        print(f"Option P&L: ${summary.get('option_pnl', 0):.2f}")
        print(f"Hedge P&L: ${summary.get('hedge_pnl', 0):.2f}")
        print(f"Transaction Costs: ${summary.get('transaction_costs', 0):.2f}")
        print(f"Max P&L: ${summary.get('max_pnl', 0):.2f}")
        print(f"Min P&L: ${summary.get('min_pnl', 0):.2f}")
        print(f"P&L Volatility: ${summary.get('pnl_volatility', 0):.2f}")
        print(f"Number of Trades: {summary.get('number_of_trades', 0)}")
        print(f"Max Drawdown: {summary.get('max_drawdown', 0):.1%}")

        if 'simulation_id' in results:
            print(
                f"\nResults saved to database (Simulation ID: {results['simulation_id']})")

        return True

    except Exception as e:
        logger.error(f"Hedging simulation failed: {e}")
        print(f"Error: {e}")
        return False


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Derivatives Automation System")

    parser.add_argument("--demo", action="store_true",
                        help="Run pricing demo")

    parser.add_argument("--run-hedge", action="store_true",
                        help="Run hedging simulation")

    # Hedging simulation parameters
    parser.add_argument("--ticker", type=str, default="AAPL",
                        help="Stock ticker symbol")

    parser.add_argument("--start", type=str,
                        default=(datetime.now() - timedelta(days=365)
                                 ).strftime('%Y-%m-%d'),
                        help="Start date (YYYY-MM-DD)")

    parser.add_argument("--end", type=str,
                        default=datetime.now().strftime('%Y-%m-%d'),
                        help="End date (YYYY-MM-DD)")

    parser.add_argument("--strike", type=float, default=150.0,
                        help="Strike price")

    parser.add_argument("--expiry", type=str,
                        default=(datetime.now() + timedelta(days=30)
                                 ).strftime('%Y-%m-%d'),
                        help="Expiry date (YYYY-MM-DD)")

    parser.add_argument("--option-type", type=str, default="call",
                        choices=["call", "put"], help="Option type")

    parser.add_argument("--position", type=str, default="long",
                        choices=["long", "short"], help="Position type")

    parser.add_argument("--notional", type=float, default=100.0,
                        help="Notional amount")

    parser.add_argument("--risk-free-rate", type=float, default=0.02,
                        help="Risk-free rate")

    parser.add_argument("--dividend-yield", type=float, default=0.0,
                        help="Dividend yield")

    parser.add_argument("--transaction-cost", type=float, default=0.01,
                        help="Transaction cost per share")

    parser.add_argument("--volatility", type=float, default=None,
                        help="Volatility (if not specified, will be estimated)")

    args = parser.parse_args()

    if args.demo:
        success = run_demo()
        sys.exit(0 if success else 1)

    elif args.run_hedge:
        success = run_hedge_simulation(
            ticker=args.ticker,
            start_date=args.start,
            end_date=args.end,
            strike=args.strike,
            expiry=args.expiry,
            option_type=args.option_type,
            position=args.position,
            notional=args.notional,
            risk_free_rate=args.risk_free_rate,
            dividend_yield=args.dividend_yield,
            transaction_cost=args.transaction_cost,
            volatility=args.volatility
        )
        sys.exit(0 if success else 1)

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()



