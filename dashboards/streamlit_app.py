"""
Streamlit dashboard for derivatives pricing and hedging.
"""

from db.storage import DatabaseManager
from backtest.backtester import HedgeBacktester
from hedging.delta_hedge import DeltaHedgeSimulator
from data_pipeline.market_data import get_current_price, estimate_volatility, fetch_option_chain
from pricing.binomial_tree import binomial_price
from pricing.black_scholes import bs_price, bs_greeks, bs_implied_vol
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import sys
import os

# Add src to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))


# Page configuration
st.set_page_config(
    page_title="Derivatives Pricing & Hedging",
    page_icon="📈",
    layout="wide"
)

st.title("📈 Derivatives Pricing & Hedging Dashboard")

# Sidebar for navigation
st.sidebar.title("Navigation")
page = st.sidebar.selectbox("Choose a page:", [
    "Option Pricing",
    "Delta Hedging Simulation",
    "Historical Results",
    "Market Data Explorer"
])

# Initialize database


@st.cache_resource
def get_database():
    return DatabaseManager()


db = get_database()


def option_pricing_page():
    """Option pricing page."""
    st.header("🎯 Option Pricing")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Parameters")

        # Input parameters
        ticker = st.text_input("Stock Ticker", value="AAPL").upper()
        option_type = st.selectbox("Option Type", ["call", "put"])

        # Try to get current price
        try:
            current_price = get_current_price(ticker)
            st.success(f"Current {ticker} price: ${current_price:.2f}")
        except:
            st.warning("Could not fetch current price. Using default.")
            current_price = 150.0

        spot_price = st.number_input(
            "Spot Price", value=float(current_price), min_value=0.01)
        strike_price = st.number_input(
            "Strike Price", value=float(current_price), min_value=0.01)

        # Date inputs
        expiry_date = st.date_input(
            "Expiry Date",
            value=datetime.now() + timedelta(days=30),
            min_value=datetime.now().date()
        )

        # Calculate time to expiry
        time_to_expiry = max(
            (expiry_date - datetime.now().date()).days / 365.25, 1/365)

        risk_free_rate = st.slider("Risk-free Rate (%)", 0.0, 10.0, 2.0) / 100
        dividend_yield = st.slider("Dividend Yield (%)", 0.0, 10.0, 0.0) / 100

        # Volatility input
        try:
            estimated_vol = estimate_volatility(ticker)
            st.info(f"Estimated volatility: {estimated_vol:.1%}")
        except:
            estimated_vol = 0.2

        volatility = st.slider("Volatility (%)", 1.0,
                               100.0, estimated_vol * 100) / 100

        # Binomial tree steps
        binomial_steps = st.slider("Binomial Tree Steps", 10, 500, 100)

    with col2:
        st.subheader("Results")

        if st.button("Calculate Prices", type="primary"):
            try:
                # Black-Scholes pricing
                bs_option_price = bs_price(
                    option_type, spot_price, strike_price, risk_free_rate,
                    dividend_yield, volatility, time_to_expiry
                )

                greeks = bs_greeks(
                    option_type, spot_price, strike_price, risk_free_rate,
                    dividend_yield, volatility, time_to_expiry
                )

                # Binomial tree pricing
                binomial_option_price = binomial_price(
                    option_type, spot_price, strike_price, risk_free_rate,
                    dividend_yield, volatility, time_to_expiry, N=binomial_steps
                )

                # Display results
                st.markdown("### Black-Scholes Results")
                col_bs1, col_bs2 = st.columns(2)

                with col_bs1:
                    st.metric("Option Price", f"${bs_option_price:.2f}")
                    st.metric("Delta", f"{greeks['delta']:.4f}")
                    st.metric("Gamma", f"{greeks['gamma']:.4f}")

                with col_bs2:
                    st.metric("Vega", f"{greeks['vega']:.2f}")
                    st.metric("Theta", f"${greeks['theta']:.2f}")
                    st.metric("Rho", f"{greeks['rho']:.2f}")

                st.markdown("### Binomial Tree Results")
                st.metric("Option Price", f"${binomial_option_price:.2f}")

                price_diff = binomial_option_price - bs_option_price
                st.metric("Difference from BS", f"${price_diff:.2f}")

                # Save to database
                record_id = db.save_pricing_result(
                    ticker=ticker,
                    option_type=option_type,
                    strike=strike_price,
                    expiry=expiry_date.strftime('%Y-%m-%d'),
                    spot_price=spot_price,
                    risk_free_rate=risk_free_rate,
                    dividend_yield=dividend_yield,
                    volatility=volatility,
                    time_to_expiry=time_to_expiry,
                    bs_price=bs_option_price,
                    binomial_price=binomial_option_price,
                    greeks=greeks
                )

                st.success(f"Results saved to database (ID: {record_id})")

            except Exception as e:
                st.error(f"Error calculating prices: {e}")


def hedging_simulation_page():
    """Delta hedging simulation page."""
    st.header("⚖️ Delta Hedging Simulation")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Simulation Parameters")

        ticker = st.text_input(
            "Stock Ticker", value="AAPL", key="hedge_ticker").upper()
        option_type = st.selectbox(
            "Option Type", ["call", "put"], key="hedge_option_type")
        position = st.selectbox(
            "Position", ["long", "short"], key="hedge_position")

        # Try to get current price
        try:
            current_price = get_current_price(ticker)
            st.success(f"Current {ticker} price: ${current_price:.2f}")
            default_strike = float(current_price)
        except:
            st.warning("Could not fetch current price.")
            default_strike = 150.0

        strike_price = st.number_input(
            "Strike Price", value=default_strike, min_value=0.01, key="hedge_strike")
        notional = st.number_input(
            "Notional (shares)", value=100.0, min_value=1.0, key="hedge_notional")

        # Date range
        col_date1, col_date2 = st.columns(2)
        with col_date1:
            start_date = st.date_input(
                "Start Date",
                value=datetime.now() - timedelta(days=90),
                key="hedge_start"
            )

        with col_date2:
            end_date = st.date_input(
                "End Date",
                value=datetime.now() - timedelta(days=1),
                key="hedge_end"
            )

        expiry_date = st.date_input(
            "Expiry Date",
            value=end_date + timedelta(days=30),
            min_value=end_date,
            key="hedge_expiry"
        )

        # Advanced parameters
        with st.expander("Advanced Parameters"):
            risk_free_rate = st.slider(
                "Risk-free Rate (%)", 0.0, 10.0, 2.0, key="hedge_rfr") / 100
            dividend_yield = st.slider(
                "Dividend Yield (%)", 0.0, 10.0, 0.0, key="hedge_div") / 100
            transaction_cost = st.number_input(
                "Transaction Cost per Share ($)", value=0.01, min_value=0.0, key="hedge_tc")

            try:
                estimated_vol = estimate_volatility(ticker)
                default_vol = estimated_vol * 100
            except:
                default_vol = 20.0

            volatility = st.slider("Volatility (%)", 1.0,
                                   100.0, default_vol, key="hedge_vol") / 100

    with col2:
        st.subheader("Simulation Results")

        if st.button("Run Simulation", type="primary"):
            try:
                with st.spinner("Running simulation..."):
                    # Create backtester
                    backtester = HedgeBacktester(db)

                    # Run simulation
                    results = backtester.run_backtest(
                        ticker=ticker,
                        option_type=option_type,
                        strike=strike_price,
                        expiry=expiry_date.strftime('%Y-%m-%d'),
                        position=position,
                        start_date=start_date.strftime('%Y-%m-%d'),
                        end_date=end_date.strftime('%Y-%m-%d'),
                        notional=notional,
                        risk_free_rate=risk_free_rate,
                        dividend_yield=dividend_yield,
                        transaction_cost_per_share=transaction_cost,
                        initial_volatility=volatility,
                        save_to_db=True
                    )

                # Display summary statistics
                summary = results['summary_stats']
                daily_results = results['daily_results']

                st.markdown("### Summary Statistics")

                col_s1, col_s2, col_s3 = st.columns(3)

                with col_s1:
                    st.metric(
                        "Final P&L", f"${summary.get('final_pnl', 0):.2f}")
                    st.metric("Option P&L",
                              f"${summary.get('option_pnl', 0):.2f}")

                with col_s2:
                    st.metric(
                        "Hedge P&L", f"${summary.get('hedge_pnl', 0):.2f}")
                    st.metric("Transaction Costs",
                              f"${summary.get('transaction_costs', 0):.2f}")

                with col_s3:
                    st.metric("Number of Trades",
                              f"{summary.get('number_of_trades', 0)}")
                    st.metric("Max Drawdown",
                              f"{summary.get('max_drawdown', 0):.1%}")

                # Plot results
                if not daily_results.empty:
                    st.markdown("### P&L Evolution")

                    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))

                    # P&L plot
                    ax1.plot(
                        daily_results['date'], daily_results['total_pnl'], label='Total P&L', linewidth=2)
                    ax1.plot(
                        daily_results['date'], daily_results['option_pnl'], label='Option P&L', alpha=0.7)
                    ax1.plot(
                        daily_results['date'], daily_results['hedge_pnl'], label='Hedge P&L', alpha=0.7)
                    ax1.set_ylabel('P&L ($)')
                    ax1.set_title('Portfolio P&L Over Time')
                    ax1.legend()
                    ax1.grid(True, alpha=0.3)

                    # Stock price and delta
                    ax2_twin = ax2.twinx()
                    ax2.plot(
                        daily_results['date'], daily_results['stock_price'], label='Stock Price', color='black')
                    ax2_twin.plot(
                        daily_results['date'], daily_results['delta'], label='Delta', color='red', alpha=0.7)

                    ax2.set_ylabel('Stock Price ($)')
                    ax2_twin.set_ylabel('Delta')
                    ax2.set_xlabel('Date')
                    ax2.set_title('Stock Price and Option Delta')
                    ax2.grid(True, alpha=0.3)

                    # Combine legends
                    lines1, labels1 = ax2.get_legend_handles_labels()
                    lines2, labels2 = ax2_twin.get_legend_handles_labels()
                    ax2.legend(lines1 + lines2, labels1 +
                               labels2, loc='upper left')

                    plt.tight_layout()
                    st.pyplot(fig)

                if 'simulation_id' in results:
                    st.success(
                        f"Simulation saved to database (ID: {results['simulation_id']})")

            except Exception as e:
                st.error(f"Simulation failed: {e}")


def historical_results_page():
    """Historical results page."""
    st.header("📊 Historical Results")

    col1, col2 = st.columns([1, 2])

    with col1:
        st.subheader("Filters")

        # Get available tickers from database
        try:
            all_results = db.get_simulation_results(limit=1000)
            if not all_results.empty:
                available_tickers = sorted(all_results['ticker'].unique())
            else:
                available_tickers = ['AAPL', 'MSFT', 'GOOGL']
        except:
            available_tickers = ['AAPL', 'MSFT', 'GOOGL']

        selected_ticker = st.selectbox("Ticker", ['All'] + available_tickers)

        result_type = st.selectbox("Result Type", [
            "Simulation Results",
            "Pricing History"
        ])

        limit = st.slider("Number of Results", 10, 500, 50)

    with col2:
        st.subheader("Results")

        try:
            if result_type == "Simulation Results":
                ticker_filter = None if selected_ticker == 'All' else selected_ticker
                results_df = db.get_simulation_results(
                    ticker=ticker_filter, limit=limit)

                if not results_df.empty:
                    # Display key columns
                    display_cols = [
                        'ticker', 'option_type', 'strike', 'expiry', 'position',
                        'final_pnl', 'option_pnl', 'hedge_pnl', 'transaction_costs',
                        'created_at'
                    ]

                    available_cols = [
                        col for col in display_cols if col in results_df.columns]
                    display_df = results_df[available_cols].copy()

                    # Format numeric columns
                    numeric_cols = ['final_pnl', 'option_pnl',
                                    'hedge_pnl', 'transaction_costs']
                    for col in numeric_cols:
                        if col in display_df.columns:
                            display_df[col] = display_df[col].apply(
                                lambda x: f"${x:.2f}" if pd.notna(x) else "N/A")

                    st.dataframe(display_df, use_container_width=True)

                    # Summary statistics
                    if len(results_df) > 1:
                        st.subheader("Summary Statistics")

                        col_stat1, col_stat2, col_stat3 = st.columns(3)

                        with col_stat1:
                            avg_pnl = results_df['final_pnl'].mean()
                            st.metric("Average P&L", f"${avg_pnl:.2f}")

                        with col_stat2:
                            win_rate = (results_df['final_pnl'] > 0).mean()
                            st.metric("Win Rate", f"{win_rate:.1%}")

                        with col_stat3:
                            total_trades = len(results_df)
                            st.metric("Total Simulations", f"{total_trades}")

                else:
                    st.info("No simulation results found.")

            else:  # Pricing History
                ticker_filter = None if selected_ticker == 'All' else selected_ticker
                pricing_df = db.get_pricing_history(
                    ticker=ticker_filter, limit=limit)

                if not pricing_df.empty:
                    # Display key columns
                    display_cols = [
                        'ticker', 'option_type', 'strike', 'expiry',
                        'spot_price', 'bs_price', 'binomial_price',
                        'delta', 'gamma', 'vega', 'theta', 'created_at'
                    ]

                    available_cols = [
                        col for col in display_cols if col in pricing_df.columns]
                    display_df = pricing_df[available_cols].copy()

                    # Format numeric columns
                    numeric_cols = [
                        'spot_price', 'bs_price', 'binomial_price', 'delta', 'gamma', 'vega', 'theta']
                    for col in numeric_cols:
                        if col in display_df.columns:
                            if col in ['spot_price', 'bs_price', 'binomial_price', 'vega', 'theta']:
                                display_df[col] = display_df[col].apply(
                                    lambda x: f"${x:.2f}" if pd.notna(x) else "N/A")
                            else:
                                display_df[col] = display_df[col].apply(
                                    lambda x: f"{x:.4f}" if pd.notna(x) else "N/A")

                    st.dataframe(display_df, use_container_width=True)

                else:
                    st.info("No pricing history found.")

        except Exception as e:
            st.error(f"Error loading results: {e}")


def market_data_page():
    """Market data explorer page."""
    st.header("🌐 Market Data Explorer")

    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Stock Data")

        ticker = st.text_input("Stock Ticker", value="AAPL",
                               key="market_ticker").upper()

        if st.button("Fetch Current Data", key="fetch_current"):
            try:
                with st.spinner("Fetching data..."):
                    current_price = get_current_price(ticker)
                    volatility = estimate_volatility(ticker)

                st.success("Data fetched successfully!")

                col_data1, col_data2 = st.columns(2)

                with col_data1:
                    st.metric("Current Price", f"${current_price:.2f}")

                with col_data2:
                    st.metric("Estimated Volatility", f"{volatility:.1%}")

            except Exception as e:
                st.error(f"Error fetching data: {e}")

    with col2:
        st.subheader("Option Chain")

        if st.button("Fetch Option Chain", key="fetch_options"):
            try:
                with st.spinner("Fetching option chain..."):
                    option_chain = fetch_option_chain(ticker)

                if not option_chain.empty:
                    st.success(f"Found {len(option_chain)} options")

                    # Filter and display
                    if 'type' in option_chain.columns:
                        option_type_filter = st.selectbox(
                            "Option Type", ['All', 'call', 'put'], key="option_filter")

                        if option_type_filter != 'All':
                            filtered_chain = option_chain[option_chain['type']
                                                          == option_type_filter]
                        else:
                            filtered_chain = option_chain
                    else:
                        filtered_chain = option_chain

                    # Display top options
                    if not filtered_chain.empty:
                        display_cols = ['strike', 'expiry', 'type',
                                        'bid', 'ask', 'lastPrice', 'volume']
                        available_cols = [
                            col for col in display_cols if col in filtered_chain.columns]

                        st.dataframe(
                            filtered_chain[available_cols].head(20),
                            use_container_width=True
                        )
                    else:
                        st.info("No options found with current filters.")

                else:
                    st.warning("No option chain data available.")

            except Exception as e:
                st.error(f"Error fetching option chain: {e}")


# Main page routing
if page == "Option Pricing":
    option_pricing_page()
elif page == "Delta Hedging Simulation":
    hedging_simulation_page()
elif page == "Historical Results":
    historical_results_page()
elif page == "Market Data Explorer":
    market_data_page()

# Footer
st.sidebar.markdown("---")
st.sidebar.markdown("**Derivatives Pricing & Hedging System**")
st.sidebar.markdown("Built with Streamlit")



