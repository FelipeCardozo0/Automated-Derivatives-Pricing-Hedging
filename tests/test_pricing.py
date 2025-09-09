"""
Tests for pricing modules.
"""

from pricing.binomial_tree import binomial_price, binomial_greeks
from pricing.black_scholes import bs_price, bs_greeks, bs_implied_vol
import pytest
import numpy as np
from datetime import datetime, timedelta
import sys
import os

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))


class TestBlackScholes:
    """Test Black-Scholes pricing."""

    def test_call_price_basic(self):
        """Test basic call option pricing."""
        price = bs_price("call", 100, 100, 0.05, 0.0, 0.2, 1.0)
        assert price > 0
        assert price < 100  # Call price should be less than spot for ATM

    def test_put_price_basic(self):
        """Test basic put option pricing."""
        price = bs_price("put", 100, 100, 0.05, 0.0, 0.2, 1.0)
        assert price > 0
        assert price < 100  # Put price should be less than spot for ATM

    def test_put_call_parity(self):
        """Test put-call parity relationship."""
        S, K, r, q, sigma, T = 100, 100, 0.05, 0.0, 0.2, 1.0

        call_price = bs_price("call", S, K, r, q, sigma, T)
        put_price = bs_price("put", S, K, r, q, sigma, T)

        # Put-call parity: C - P = S*e^(-q*T) - K*e^(-r*T)
        expected_diff = S * np.exp(-q * T) - K * np.exp(-r * T)
        actual_diff = call_price - put_price

        assert abs(actual_diff - expected_diff) < 1e-10

    def test_greeks_calculation(self):
        """Test Greeks calculation."""
        greeks = bs_greeks("call", 100, 100, 0.05, 0.0, 0.2, 1.0)

        # Check that all Greeks are present
        required_greeks = ["delta", "gamma", "vega", "theta", "rho"]
        for greek in required_greeks:
            assert greek in greeks
            assert isinstance(greeks[greek], (int, float))

        # Delta should be between 0 and 1 for calls
        assert 0 < greeks["delta"] < 1

        # Gamma should be positive
        assert greeks["gamma"] > 0

        # Vega should be positive
        assert greeks["vega"] > 0

    def test_put_greeks(self):
        """Test put option Greeks."""
        greeks = bs_greeks("put", 100, 100, 0.05, 0.0, 0.2, 1.0)

        # Delta should be negative for puts
        assert -1 < greeks["delta"] < 0

        # Gamma should be positive (same as calls)
        assert greeks["gamma"] > 0

    def test_edge_cases(self):
        """Test edge cases for numerical stability."""
        # Very low volatility
        price_low_vol = bs_price("call", 100, 100, 0.05, 0.0, 0.001, 1.0)
        assert price_low_vol > 0

        # Very short time to expiry
        price_short_time = bs_price("call", 100, 100, 0.05, 0.0, 0.2, 0.001)
        assert price_short_time >= 0

        # Deep ITM call
        price_itm = bs_price("call", 150, 100, 0.05, 0.0, 0.2, 1.0)
        assert price_itm > 50  # Should be worth at least intrinsic value

    def test_implied_volatility(self):
        """Test implied volatility calculation."""
        # Calculate option price with known volatility
        S, K, r, q, sigma, T = 100, 100, 0.05, 0.0, 0.25, 1.0
        option_price = bs_price("call", S, K, r, q, sigma, T)

        # Calculate implied volatility
        implied_vol = bs_implied_vol("call", option_price, S, K, r, q, T)

        # Should be close to original volatility
        assert abs(implied_vol - sigma) < 1e-4

    def test_invalid_option_type(self):
        """Test invalid option type raises error."""
        with pytest.raises(ValueError):
            bs_price("invalid", 100, 100, 0.05, 0.0, 0.2, 1.0)


class TestBinomialTree:
    """Test binomial tree pricing."""

    def test_european_convergence(self):
        """Test that binomial converges to Black-Scholes for European options."""
        S, K, r, q, sigma, T = 100, 100, 0.05, 0.0, 0.2, 1.0

        # Black-Scholes price
        bs_call_price = bs_price("call", S, K, r, q, sigma, T)

        # Binomial prices with increasing steps
        binomial_call_price = binomial_price(
            "call", S, K, r, q, sigma, T, N=500, american=False)

        # Should converge to within 1% of BS price
        assert abs(binomial_call_price - bs_call_price) / bs_call_price < 0.01

    def test_american_vs_european(self):
        """Test American vs European option pricing."""
        S, K, r, q, sigma, T = 100, 120, 0.05, 0.0, 0.3, 1.0

        # European put
        european_put = binomial_price(
            "put", S, K, r, q, sigma, T, N=100, american=False)

        # American put
        american_put = binomial_price(
            "put", S, K, r, q, sigma, T, N=100, american=True)

        # American put should be worth at least as much as European put
        assert american_put >= european_put

    def test_binomial_greeks(self):
        """Test binomial Greeks calculation."""
        greeks = binomial_greeks("call", 100, 100, 0.05, 0.0, 0.2, 1.0, N=100)

        # Check that Greeks are calculated
        assert "delta" in greeks
        assert "gamma" in greeks
        assert "vega" in greeks
        assert "theta" in greeks

        # Delta should be reasonable for ATM call
        assert 0.3 < greeks["delta"] < 0.7

    def test_minimum_steps(self):
        """Test minimum number of steps."""
        # Should work with minimum steps
        price = binomial_price("call", 100, 100, 0.05, 0.0, 0.2, 1.0, N=1)
        assert price > 0

    def test_intrinsic_value(self):
        """Test that option price is at least intrinsic value."""
        # Deep ITM call
        price = binomial_price("call", 150, 100, 0.05, 0.0, 0.2, 1.0, N=50)
        intrinsic = max(150 - 100, 0)
        assert price >= intrinsic - 1e-6  # Allow small numerical error


class TestPricingConsistency:
    """Test consistency between different pricing methods."""

    def test_bs_binomial_consistency(self):
        """Test consistency between BS and binomial for European options."""
        test_cases = [
            # (S, K, r, q, sigma, T)
            (100, 100, 0.05, 0.0, 0.2, 1.0),  # ATM
            (100, 90, 0.05, 0.0, 0.2, 1.0),   # ITM
            (100, 110, 0.05, 0.0, 0.2, 1.0),  # OTM
            (100, 100, 0.05, 0.02, 0.3, 0.5),  # With dividend
        ]

        for S, K, r, q, sigma, T in test_cases:
            for option_type in ["call", "put"]:
                bs_price_val = bs_price(option_type, S, K, r, q, sigma, T)
                binomial_price_val = binomial_price(
                    option_type, S, K, r, q, sigma, T, N=200, american=False)

                # Should be within 2% of each other
                relative_error = abs(binomial_price_val -
                                     bs_price_val) / bs_price_val
                assert relative_error < 0.02, f"Large difference for {option_type}: BS={bs_price_val:.4f}, Binomial={binomial_price_val:.4f}"


if __name__ == "__main__":
    pytest.main([__file__])



