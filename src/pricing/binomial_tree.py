"""
Binomial tree option pricing model implementation.
"""

import numpy as np
from typing import Literal
from utils.math_tools import ensure_positive


def binomial_price(
    option_type: Literal["call", "put"],
    S: float,
    K: float,
    r: float,
    q: float,
    sigma: float,
    T: float,
    N: int = 100,
    american: bool = False
) -> float:
    """
    Calculate option price using binomial tree model.

    Args:
        option_type: "call" or "put"
        S: Current stock price
        K: Strike price
        r: Risk-free rate (annualized)
        q: Dividend yield (annualized)
        sigma: Volatility (annualized)
        T: Time to expiry in years
        N: Number of time steps
        american: Whether option is American (True) or European (False)

    Returns:
        Option price
    """
    # Ensure numerical stability
    S = ensure_positive(S)
    K = ensure_positive(K)
    sigma = ensure_positive(sigma)
    T = ensure_positive(T)
    N = max(N, 1)

    # Time step
    dt = T / N

    # Up and down factors
    u = np.exp(sigma * np.sqrt(dt))
    d = 1 / u

    # Risk-neutral probability
    p = (np.exp((r - q) * dt) - d) / (u - d)

    # Validate probability
    if p < 0 or p > 1:
        raise ValueError(f"Invalid risk-neutral probability: {p}")

    # Initialize stock price tree
    stock_prices = np.zeros((N + 1, N + 1))

    # Fill stock prices at maturity
    for j in range(N + 1):
        stock_prices[N, j] = S * (u ** j) * (d ** (N - j))

    # Initialize option values at maturity
    option_values = np.zeros((N + 1, N + 1))

    for j in range(N + 1):
        if option_type.lower() == "call":
            option_values[N, j] = max(stock_prices[N, j] - K, 0)
        elif option_type.lower() == "put":
            option_values[N, j] = max(K - stock_prices[N, j], 0)
        else:
            raise ValueError(
                f"Invalid option_type: {option_type}. Must be 'call' or 'put'")

    # Work backwards through the tree
    discount_factor = np.exp(-r * dt)

    for i in range(N - 1, -1, -1):
        for j in range(i + 1):
            # Calculate stock price at this node
            stock_prices[i, j] = S * (u ** j) * (d ** (i - j))

            # Calculate option value by risk-neutral expectation
            option_values[i, j] = discount_factor * (
                p * option_values[i + 1, j + 1] +
                (1 - p) * option_values[i + 1, j]
            )

            # For American options, check early exercise
            if american:
                if option_type.lower() == "call":
                    exercise_value = max(stock_prices[i, j] - K, 0)
                else:  # put
                    exercise_value = max(K - stock_prices[i, j], 0)

                option_values[i, j] = max(option_values[i, j], exercise_value)

    return option_values[0, 0]


def binomial_greeks(
    option_type: Literal["call", "put"],
    S: float,
    K: float,
    r: float,
    q: float,
    sigma: float,
    T: float,
    N: int = 100,
    american: bool = False,
    bump_size: float = 0.01
) -> dict:
    """
    Calculate option Greeks using finite differences on binomial tree.

    Args:
        option_type: "call" or "put"
        S: Current stock price
        K: Strike price
        r: Risk-free rate (annualized)
        q: Dividend yield (annualized)
        sigma: Volatility (annualized)
        T: Time to expiry in years
        N: Number of time steps
        american: Whether option is American (True) or European (False)
        bump_size: Size of bump for finite differences

    Returns:
        Dictionary with Delta and Gamma
    """
    # Base price
    base_price = binomial_price(option_type, S, K, r, q, sigma, T, N, american)

    # Delta calculation
    price_up = binomial_price(
        option_type, S * (1 + bump_size), K, r, q, sigma, T, N, american)
    price_down = binomial_price(
        option_type, S * (1 - bump_size), K, r, q, sigma, T, N, american)
    delta = (price_up - price_down) / (2 * S * bump_size)

    # Gamma calculation
    gamma = (price_up - 2 * base_price + price_down) / ((S * bump_size) ** 2)

    # Vega calculation (bump volatility by 1%)
    vega_bump = 0.01
    price_vega_up = binomial_price(
        option_type, S, K, r, q, sigma + vega_bump, T, N, american)
    vega = price_vega_up - base_price

    # Theta calculation (bump time by 1 day)
    theta_bump = 1 / 365
    if T > theta_bump:
        price_theta = binomial_price(
            option_type, S, K, r, q, sigma, T - theta_bump, N, american)
        theta = price_theta - base_price
    else:
        theta = 0.0

    return {
        "delta": delta,
        "gamma": gamma,
        "vega": vega,
        "theta": theta
    }
