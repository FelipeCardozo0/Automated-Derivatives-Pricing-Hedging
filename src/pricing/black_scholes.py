"""
Black-Scholes option pricing model implementation.
"""

import numpy as np
from typing import Dict, Literal, Union
from utils.math_tools import norm_cdf, norm_pdf, ensure_positive


def bs_price(
    option_type: Literal["call", "put"],
    S: float,
    K: float,
    r: float,
    q: float,
    sigma: float,
    T: float
) -> float:
    """
    Calculate Black-Scholes option price.

    Args:
        option_type: "call" or "put"
        S: Current stock price
        K: Strike price
        r: Risk-free rate (annualized)
        q: Dividend yield (annualized)
        sigma: Volatility (annualized)
        T: Time to expiry in years

    Returns:
        Option price
    """
    # Ensure numerical stability
    S = ensure_positive(S)
    K = ensure_positive(K)
    sigma = ensure_positive(sigma)
    T = ensure_positive(T)

    # Calculate d1 and d2
    d1 = (np.log(S / K) + (r - q + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)

    if option_type.lower() == "call":
        price = S * np.exp(-q * T) * norm_cdf(d1) - K * \
            np.exp(-r * T) * norm_cdf(d2)
    elif option_type.lower() == "put":
        price = K * np.exp(-r * T) * norm_cdf(-d2) - S * \
            np.exp(-q * T) * norm_cdf(-d1)
    else:
        raise ValueError(
            f"Invalid option_type: {option_type}. Must be 'call' or 'put'")

    return max(price, 0.0)  # Ensure non-negative price


def bs_greeks(
    option_type: Literal["call", "put"],
    S: float,
    K: float,
    r: float,
    q: float,
    sigma: float,
    T: float
) -> Dict[str, float]:
    """
    Calculate Black-Scholes Greeks.

    Args:
        option_type: "call" or "put"
        S: Current stock price
        K: Strike price
        r: Risk-free rate (annualized)
        q: Dividend yield (annualized)
        sigma: Volatility (annualized)
        T: Time to expiry in years

    Returns:
        Dictionary with Delta, Gamma, Vega, Theta, Rho
    """
    # Ensure numerical stability
    S = ensure_positive(S)
    K = ensure_positive(K)
    sigma = ensure_positive(sigma)
    T = ensure_positive(T)

    # Calculate d1 and d2
    d1 = (np.log(S / K) + (r - q + 0.5 * sigma**2) * T) / (sigma * np.sqrt(T))
    d2 = d1 - sigma * np.sqrt(T)

    # Common terms
    exp_minus_qT = np.exp(-q * T)
    exp_minus_rT = np.exp(-r * T)
    sqrt_T = np.sqrt(T)

    # Delta
    if option_type.lower() == "call":
        delta = exp_minus_qT * norm_cdf(d1)
    else:  # put
        delta = -exp_minus_qT * norm_cdf(-d1)

    # Gamma (same for calls and puts)
    gamma = (exp_minus_qT * norm_pdf(d1)) / (S * sigma * sqrt_T)

    # Vega (same for calls and puts)
    vega = S * exp_minus_qT * \
        norm_pdf(d1) * sqrt_T / 100  # Per 1% change in vol

    # Theta
    term1 = -(S * exp_minus_qT * norm_pdf(d1) * sigma) / (2 * sqrt_T)
    if option_type.lower() == "call":
        term2 = q * S * exp_minus_qT * norm_cdf(d1)
        term3 = -r * K * exp_minus_rT * norm_cdf(d2)
        theta = (term1 + term2 + term3) / 365  # Per day
    else:  # put
        term2 = -q * S * exp_minus_qT * norm_cdf(-d1)
        term3 = r * K * exp_minus_rT * norm_cdf(-d2)
        theta = (term1 + term2 + term3) / 365  # Per day

    # Rho
    if option_type.lower() == "call":
        rho = K * T * exp_minus_rT * \
            norm_cdf(d2) / 100  # Per 1% change in rate
    else:  # put
        rho = -K * T * exp_minus_rT * \
            norm_cdf(-d2) / 100  # Per 1% change in rate

    return {
        "delta": delta,
        "gamma": gamma,
        "vega": vega,
        "theta": theta,
        "rho": rho
    }


def bs_implied_vol(
    option_type: Literal["call", "put"],
    option_price: float,
    S: float,
    K: float,
    r: float,
    q: float,
    T: float,
    initial_guess: float = 0.2,
    max_iterations: int = 100,
    tolerance: float = 1e-6
) -> float:
    """
    Calculate implied volatility using Newton-Raphson method.

    Args:
        option_type: "call" or "put"
        option_price: Market price of option
        S: Current stock price
        K: Strike price
        r: Risk-free rate (annualized)
        q: Dividend yield (annualized)
        T: Time to expiry in years
        initial_guess: Starting volatility guess
        max_iterations: Maximum iterations
        tolerance: Convergence tolerance

    Returns:
        Implied volatility
    """
    sigma = initial_guess

    for _ in range(max_iterations):
        # Calculate price and vega at current volatility
        price = bs_price(option_type, S, K, r, q, sigma, T)
        greeks = bs_greeks(option_type, S, K, r, q, sigma, T)
        vega = greeks["vega"] * 100  # Convert back to per unit change

        # Newton-Raphson update
        price_diff = price - option_price

        if abs(price_diff) < tolerance:
            return sigma

        if abs(vega) < 1e-10:  # Avoid division by zero
            break

        sigma = sigma - price_diff / vega
        sigma = max(sigma, 1e-6)  # Ensure positive volatility

    return sigma
