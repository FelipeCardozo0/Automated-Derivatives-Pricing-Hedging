# Derivatives Pricing & Hedging System

A comprehensive Python system for derivatives pricing, delta hedging simulation, and risk management. Built for quantitative finance professionals and researchers.

## 🚀 Features

- **Option Pricing Models**

  - Black-Scholes closed-form solutions for European options
  - Binomial tree pricing for American options
  - Greeks calculation (Delta, Gamma, Vega, Theta, Rho)
  - Implied volatility estimation

- **Market Data Integration**

  - Real-time and historical data fetching via yfinance
  - Option chain data retrieval
  - Volatility estimation from historical returns
  - Data caching for performance

- **Delta Hedging Simulation**

  - Dynamic delta hedging with customizable rebalancing frequency
  - P&L tracking and decomposition
  - Transaction cost modeling
  - Risk metrics calculation

- **Data Storage & Analysis**

  - SQLite database for results persistence
  - Historical simulation tracking
  - Performance analytics and reporting

- **Interactive Dashboard**
  - Streamlit web interface for pricing and simulation
  - Real-time market data visualization
  - Historical results analysis

## 📋 Requirements

- Python 3.11+
- Dependencies listed in `requirements.txt`

## 🛠️ Installation

1. **Clone the repository**

   ```bash
   git clone <repository-url>
   cd derivatives_automation
   ```

2. **Install dependencies**

   ```bash
   pip install -r requirements.txt
   ```

3. **Verify installation**
   ```bash
   pytest
   ```

## 🏃 Quick Start

### 1. Run Pricing Demo

```bash
python -m src.main --demo
```

This will:

- Fetch current AAPL price
- Calculate Black-Scholes and binomial option prices
- Display Greeks
- Save results to database

### 2. Launch Interactive Dashboard

```bash
streamlit run dashboards/streamlit_app.py
```

Navigate to the displayed URL to access the web interface with:

- Option pricing calculator
- Delta hedging simulator
- Historical results viewer
- Market data explorer

### 3. Run Delta Hedging Simulation

```bash
python -m src.main --run-hedge --ticker AAPL --start 2023-01-01 --end 2023-12-31 --strike 150 --expiry 2024-01-19
```

## 📚 Usage Examples

### Option Pricing

```python
from src.pricing.black_scholes import bs_price, bs_greeks
from src.pricing.binomial_tree import binomial_price

# Black-Scholes pricing
price = bs_price("call", S=100, K=100, r=0.05, q=0.0, sigma=0.2, T=1.0)
greeks = bs_greeks("call", S=100, K=100, r=0.05, q=0.0, sigma=0.2, T=1.0)

# Binomial tree pricing (American option)
american_price = binomial_price("put", S=100, K=105, r=0.05, q=0.0,
                               sigma=0.25, T=1.0, N=100, american=True)
```

### Market Data

```python
from src.data_pipeline.market_data import fetch_historical, get_current_price

# Get current stock price
current_price = get_current_price("AAPL")

# Fetch historical data
data = fetch_historical("AAPL", "2023-01-01", "2023-12-31")
```

### Delta Hedging Simulation

```python
from src.hedging.delta_hedge import DeltaHedgeSimulator

# Create simulator
simulator = DeltaHedgeSimulator(
    ticker="AAPL",
    option_type="call",
    strike=150.0,
    expiry="2024-03-15",
    position="long",
    notional=100.0
)

# Run simulation
results = simulator.run_simulation(
    start_date="2023-01-01",
    end_date="2023-12-31"
)

# Get summary statistics
stats = simulator.get_summary_stats()
print(f"Final P&L: ${stats['final_pnl']:.2f}")
```

## 🧪 Testing

Run the complete test suite:

```bash
pytest
```

Run specific test modules:

```bash
pytest tests/test_pricing.py
pytest tests/test_hedging.py
pytest tests/test_data_pipeline.py
pytest tests/test_backtester.py
```

Run with coverage:

```bash
pytest --cov=src
```

## 📊 CLI Reference

### Demo Mode

```bash
python -m src.main --demo
```

### Hedging Simulation

```bash
python -m src.main --run-hedge [OPTIONS]
```

**Options:**

- `--ticker`: Stock ticker (default: AAPL)
- `--start`: Start date YYYY-MM-DD
- `--end`: End date YYYY-MM-DD
- `--strike`: Strike price
- `--expiry`: Expiry date YYYY-MM-DD
- `--option-type`: call or put (default: call)
- `--position`: long or short (default: long)
- `--notional`: Notional amount (default: 100)
- `--risk-free-rate`: Risk-free rate (default: 0.02)
- `--dividend-yield`: Dividend yield (default: 0.0)
- `--transaction-cost`: Cost per share (default: 0.01)
- `--volatility`: Override volatility estimate

**Example:**

```bash
python -m src.main --run-hedge \
  --ticker MSFT \
  --start 2023-01-01 \
  --end 2023-06-30 \
  --strike 300 \
  --expiry 2023-07-21 \
  --option-type put \
  --position short \
  --notional 200 \
  --transaction-cost 0.005
```

## 🏗️ Project Structure

```
derivatives_automation/
├── data/                    # Data storage
│   ├── historical/         # Cached market data
│   └── logs/              # Application logs
├── notebooks/             # Jupyter notebooks
│   ├── 01_black_scholes.ipynb
│   └── 02_binomial_tree.ipynb
├── src/                   # Source code
│   ├── pricing/           # Pricing models
│   ├── data_pipeline/     # Market data
│   ├── hedging/          # Hedging simulation
│   ├── backtest/         # Backtesting framework
│   ├── utils/            # Utility functions
│   ├── db/               # Database operations
│   └── main.py           # CLI interface
├── dashboards/           # Web interfaces
│   └── streamlit_app.py  # Streamlit dashboard
├── tests/                # Unit tests
└── requirements.txt      # Dependencies
```

## 🔬 Mathematical Models

### Black-Scholes Model

The system implements the standard Black-Scholes formula:

**Call Option:**

```
C = S₀e^(-qT)N(d₁) - Ke^(-rT)N(d₂)
```

**Put Option:**

```
P = Ke^(-rT)N(-d₂) - S₀e^(-qT)N(-d₁)
```

Where:

```
d₁ = [ln(S₀/K) + (r - q + σ²/2)T] / (σ√T)
d₂ = d₁ - σ√T
```

### Greeks

- **Delta (Δ)**: ∂V/∂S - Price sensitivity to underlying
- **Gamma (Γ)**: ∂²V/∂S² - Delta sensitivity to underlying
- **Vega (ν)**: ∂V/∂σ - Price sensitivity to volatility
- **Theta (Θ)**: ∂V/∂t - Time decay
- **Rho (ρ)**: ∂V/∂r - Interest rate sensitivity

### Binomial Tree Model

Implements the Cox-Ross-Rubinstein binomial model with:

- Up factor: u = e^(σ√Δt)
- Down factor: d = 1/u
- Risk-neutral probability: p = (e^((r-q)Δt) - d)/(u - d)

Supports both European and American exercise styles.

## ⚙️ Configuration

### Database

- Default: SQLite database (`derivatives.db`)
- Tables: `simulation_results`, `simulation_daily`, `pricing_results`

### Data Caching

- Historical data cached in `data/historical/`
- Cache files: `{TICKER}.csv`

### Logging

- Application logs in `data/logs/`
- Configurable log levels

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## ⚠️ Disclaimer

This software is for educational and research purposes only. It is not intended for production trading or investment decisions. Past performance does not guarantee future results. Use at your own risk.

## 🆘 Support

For issues and questions:

1. Check existing GitHub issues
2. Review documentation and examples
3. Create a new issue with detailed description

## 📈 Performance Notes

- **Pricing**: Black-Scholes is near-instantaneous; binomial trees scale O(N²)
- **Data Fetching**: First fetch may be slow; subsequent calls use cache
- **Simulations**: Performance depends on date range and rebalancing frequency
- **Database**: SQLite suitable for development; consider PostgreSQL for production

## 🔮 Future Enhancements

- Monte Carlo pricing methods
- Exotic option support
- Multi-asset hedging
- Real-time streaming data
- Advanced volatility models
- Portfolio-level risk metrics
- Web API endpoints


