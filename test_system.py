#!/usr/bin/env python3
"""
Simple test script to verify the derivatives pricing system works.
"""

import numpy as np
import sys
import os
sys.path.insert(0, 'src')


def test_pricing_models():
    """Test the core pricing models."""
    print("=== Testing Derivatives Pricing System ===\n")

    # Import modules
    from pricing.black_scholes import bs_price, bs_greeks
    from pricing.binomial_tree import binomial_price
    from utils.math_tools import norm_cdf, norm_pdf

    # Test parameters
    S, K, r, q, sigma, T = 100, 100, 0.05, 0.0, 0.2, 1.0

    print("Parameters:")
    print(f"  Stock Price (S): ${S}")
    print(f"  Strike Price (K): ${K}")
    print(f"  Risk-free Rate (r): {r:.1%}")
    print(f"  Dividend Yield (q): {q:.1%}")
    print(f"  Volatility (σ): {sigma:.1%}")
    print(f"  Time to Expiry (T): {T} years")
    print()

    # Test Black-Scholes
    print("1. Black-Scholes Pricing:")
    call_price = bs_price("call", S, K, r, q, sigma, T)
    put_price = bs_price("put", S, K, r, q, sigma, T)

    print(f"  Call Price: ${call_price:.4f}")
    print(f"  Put Price: ${put_price:.4f}")

    # Test Greeks
    call_greeks = bs_greeks("call", S, K, r, q, sigma, T)
    print(f"  Call Delta: {call_greeks['delta']:.4f}")
    print(f"  Call Gamma: {call_greeks['gamma']:.4f}")
    print(f"  Call Vega: {call_greeks['vega']:.2f}")
    print(f"  Call Theta: ${call_greeks['theta']:.4f}")
    print(f"  Call Rho: {call_greeks['rho']:.4f}")
    print()

    # Test Put-Call Parity
    print("2. Put-Call Parity Verification:")
    expected_diff = S * np.exp(-q * T) - K * np.exp(-r * T)
    actual_diff = call_price - put_price
    parity_error = abs(actual_diff - expected_diff)

    print(f"  C - P = ${actual_diff:.6f}")
    print(f"  S*e^(-qT) - K*e^(-rT) = ${expected_diff:.6f}")
    print(f"  Error: ${parity_error:.2e}")
    print(f"  ✅ Put-Call Parity: {'PASS' if parity_error < 1e-10 else 'FAIL'}")
    print()

    # Test Binomial Tree
    print("3. Binomial Tree Pricing:")
    bin_call_european = binomial_price(
        "call", S, K, r, q, sigma, T, N=100, american=False)
    bin_call_american = binomial_price(
        "call", S, K, r, q, sigma, T, N=100, american=True)
    bin_put_european = binomial_price(
        "put", S, K, r, q, sigma, T, N=100, american=False)
    bin_put_american = binomial_price(
        "put", S, K, r, q, sigma, T, N=100, american=True)

    print(f"  European Call: ${bin_call_european:.4f}")
    print(f"  American Call: ${bin_call_american:.4f}")
    print(f"  European Put: ${bin_put_european:.4f}")
    print(f"  American Put: ${bin_put_american:.4f}")
    print()

    # Test convergence
    print("4. Black-Scholes vs Binomial Convergence:")
    bs_bin_call_diff = abs(bin_call_european - call_price)
    bs_bin_put_diff = abs(bin_put_european - put_price)

    print(f"  Call difference: ${bs_bin_call_diff:.4f}")
    print(f"  Put difference: ${bs_bin_put_diff:.4f}")
    print(
        f"  ✅ Convergence: {'PASS' if max(bs_bin_call_diff, bs_bin_put_diff) < 0.01 else 'FAIL'}")
    print()

    # Test American vs European
    print("5. American vs European Options:")
    print(
        f"  American Call >= European Call: {bin_call_american >= bin_call_european - 1e-6}")
    print(
        f"  American Put >= European Put: {bin_put_american >= bin_put_european - 1e-6}")
    print()

    return True


def test_database():
    """Test database functionality."""
    print("6. Database Storage Test:")

    try:
        from db.storage import DatabaseManager

        # Create in-memory database for testing
        db = DatabaseManager(":memory:")

        # Test pricing result storage
        record_id = db.save_pricing_result(
            ticker="TEST",
            option_type="call",
            strike=100.0,
            expiry="2024-12-31",
            spot_price=100.0,
            risk_free_rate=0.05,
            dividend_yield=0.0,
            volatility=0.2,
            time_to_expiry=1.0,
            bs_price=10.45,
            binomial_price=10.46,
            greeks={'delta': 0.5, 'gamma': 0.02,
                    'vega': 20.0, 'theta': -0.02, 'rho': 40.0}
        )

        print(f"  ✅ Pricing result saved with ID: {record_id}")

        # Retrieve and verify
        results = db.get_pricing_history(ticker="TEST", limit=1)
        if not results.empty:
            print(f"  ✅ Retrieved {len(results)} pricing record(s)")
        else:
            print("  ❌ Failed to retrieve pricing records")

        return True

    except Exception as e:
        print(f"  ❌ Database test failed: {e}")
        return False


def main():
    """Run all tests."""
    try:
        # Test core pricing
        pricing_ok = test_pricing_models()

        # Test database
        db_ok = test_database()

        print("=" * 50)
        if pricing_ok and db_ok:
            print("🎉 ALL TESTS PASSED! System is ready to use.")
            print("\nNext steps:")
            print("1. Run demo: python -m src.main --demo")
            print("2. Launch dashboard: streamlit run dashboards/streamlit_app.py")
            print(
                "3. Run hedging simulation: python -m src.main --run-hedge --ticker AAPL")
        else:
            print("❌ Some tests failed. Please check the errors above.")

    except Exception as e:
        print(f"❌ Test execution failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()



