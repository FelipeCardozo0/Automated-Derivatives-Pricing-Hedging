"""
Mathematical utility functions for derivatives pricing.
"""

import numpy as np
from scipy.stats import norm
from typing import Union


def norm_cdf(x: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
    """
    Cumulative distribution function of standard normal distribution.

    Args:
        x: Input value(s)

    Returns:
        CDF value(s)
    """
    return norm.cdf(x)


def norm_pdf(x: Union[float, np.ndarray]) -> Union[float, np.ndarray]:
    """
    Probability density function of standard normal distribution.

    Args:
        x: Input value(s)

    Returns:
        PDF value(s)
    """
    return norm.pdf(x)


def ensure_positive(value: float, min_value: float = 1e-8) -> float:
    """
    Ensure a value is positive for numerical stability.

    Args:
        value: Input value
        min_value: Minimum allowed value

    Returns:
        Value clamped to minimum
    """
    return max(value, min_value)


def annualized_volatility(returns: np.ndarray, periods_per_year: int = 252) -> float:
    """
    Calculate annualized volatility from returns.

    Args:
        returns: Array of returns
        periods_per_year: Trading periods per year (252 for daily)

    Returns:
        Annualized volatility
    """
    return np.std(returns) * np.sqrt(periods_per_year)


def time_to_expiry(expiry_date: str, current_date: str) -> float:
    """
    Calculate time to expiry in years.

    Args:
        expiry_date: Expiry date as string (YYYY-MM-DD)
        current_date: Current date as string (YYYY-MM-DD)

    Returns:
        Time to expiry in years
    """
    from datetime import datetime

    expiry = datetime.strptime(expiry_date, '%Y-%m-%d')
    current = datetime.strptime(current_date, '%Y-%m-%d')

    days_diff = (expiry - current).days
    return max(days_diff / 365.25, 1e-6)  # Avoid zero time to expiry


