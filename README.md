# ChatGPT Micro-Cap Trading System

[![CI](https://github.com/yourusername/chatgpt_microcap_project/workflows/CI/badge.svg)](https://github.com/yourusername/chatgpt_microcap_project/actions)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A production-ready algorithmic trading system for micro-cap stocks with optional OpenAI integration, comprehensive risk management, and extensive backtesting capabilities.

**⚠️ IMPORTANT DISCLAIMER**: This is experimental software for educational purposes. Trading involves substantial risk of loss. Always use paper trading mode first. Never risk money you cannot afford to lose.

## 🌟 Features

### Trading Modes
- **Backtest**: Historical simulation with realistic transaction costs and slippage
- **Paper Trading**: Live simulation with real market data, no actual trades
- **Live Trading**: Real money trading (requires explicit safety overrides)

### AI Decision Engine
- **OpenAI Integration**: GPT-4 powered trading decisions with JSON schema validation
- **Fallback Logic**: Rule-based decisions when AI is unavailable or returns invalid responses
- **Retry Mechanism**: Automatic retries with temperature adjustment for better JSON compliance

### Risk Management
- **Position Limits**: Maximum position size per stock (default: 10% of portfolio)
- **Exposure Limits**: Maximum total market exposure (default: 20% of portfolio)
- **Daily Loss Limits**: Emergency stop-loss at portfolio level (default: 10% daily loss)
- **Transaction Costs**: Realistic slippage and commission modeling

### Broker Integration
- **Alpaca Markets**: Full integration for paper and live trading
- **Simulation Mode**: Complete in-memory trading simulation with realistic fills

### Performance Analytics
- **Comprehensive Metrics**: Sharpe ratio, maximum drawdown, annualized returns
- **Equity Curves**: Daily portfolio value tracking with visualization
- **Trade Analytics**: Win/loss ratios, average holding periods

## 🚀 Quick Start

### 1. Installation

```bash
# Clone the repository
git clone <repository-url>
cd chatgpt_microcap_project

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install development dependencies (optional)
pip install -r requirements-dev.txt
```

### 2. Configuration

Copy the example configuration and customize:

```bash
cp config.yaml.example config.yaml
```

Set environment variables for API keys (never commit these to git):

```bash
export OPENAI_API_KEY="your-openai-api-key"
export ALPACA_API_KEY="your-alpaca-api-key"
export ALPACA_SECRET="your-alpaca-secret-key"
```

### 3. Run Your First Backtest

```bash
# Basic backtest with AAPL
python main.py --mode backtest --start 2023-01-01 --end 2023-03-31 --symbols AAPL

# Multi-symbol backtest
python main.py --mode backtest --start 2023-01-01 --end 2023-12-31 --symbols AAPL MSFT GOOGL
```

### 4. Paper Trading

```bash
# Paper trade with latest market data
python main.py --mode paper --symbols AAPL MSFT

# Paper trade with symbols from file
python main.py --mode paper --symbols-file watchlist.csv
```

### 5. Analyze Results

```bash
# Generate performance plots
python notebooks/plot_performance.py

# View trade logs
cat data/trades.csv
```

## 📊 Usage Examples

### Basic Backtesting
```bash
# Quick 3-month backtest
python main.py --mode backtest --start 2023-01-01 --end 2023-03-31 --symbols AAPL MSFT

# Year-long backtest with multiple symbols
python main.py --mode backtest --start 2023-01-01 --end 2023-12-31 --symbols AAPL MSFT GOOGL TSLA NVDA
```

### Paper Trading
```bash
# Single symbol paper trading
python main.py --mode paper --symbols AAPL

# Multiple symbols from command line
python main.py --mode paper --symbols AAPL MSFT GOOGL

# Load symbols from CSV file (first column should contain symbols)
python main.py --mode paper --symbols-file my_watchlist.csv
```

### Live Trading (Advanced)
```bash
# ⚠️ DANGER: Real money trading - requires multiple safety checks
ENABLE_LIVE=true python main.py --mode live --symbols AAPL
```

**Live Trading Requirements:**
- Set `ENABLE_LIVE=true` environment variable
- Configure `broker.paper: false` in config.yaml
- Valid Alpaca API credentials
- Start with small position sizes

## 🔧 Configuration Reference

### OpenAI Settings
```yaml
openai:
  use_openai: true              # Enable AI decisions
  api_key_env: OPENAI_API_KEY   # Environment variable name
  model: gpt-4                  # Model to use
  max_tokens: 150               # Max response length
  temperature: 0.7              # Creativity (0.0-1.0)
```

### Broker Settings
```yaml
broker:
  provider: alpaca              # 'alpaca' or 'none'
  paper: true                   # Use paper trading
  simulate: false               # Force simulation mode
  alpaca:
    api_key_env: ALPACA_API_KEY
    secret_env: ALPACA_SECRET
    base_url: https://paper-api.alpaca.markets
```

### Risk Management
```yaml
funds:
  starting_cash: 100000.0       # Starting capital
  max_total_exposure_pct: 0.20  # Max 20% in stocks
  max_position_pct: 0.10        # Max 10% per position

risk:
  default_stop_loss_pct: 0.15   # 15% stop loss
  max_daily_loss_pct: 0.10      # 10% daily kill switch

trade:
  slippage_pct: 0.002           # 0.2% slippage
  commission_per_trade: 1.0     # $1 per trade
```

## 📁 Project Structure

```
chatgpt_microcap_project/
├── main.py                 # Main orchestrator and CLI
├── decision_engine.py      # AI/rule-based decision logic
├── broker_adapter.py       # Trading execution and simulation
├── strategy.py             # Trading strategy implementation
├── utils.py                # Risk management and utilities
├── config.yaml.example     # Configuration template
├── requirements.txt        # Python dependencies
├── requirements-dev.txt    # Development dependencies
├── prompts/
│   ├── prompt_template.txt # AI prompt template
│   └── prompt_vars.yaml    # Prompt configuration
├── tests/                  # Unit tests
│   ├── test_utils.py
│   ├── test_decision_engine.py
│   └── test_broker_adapter.py
├── notebooks/
│   └── plot_performance.py # Performance analysis
├── data/                   # Generated logs and results
│   ├── trades.csv          # Trade history
│   ├── backtest_equity.csv # Daily portfolio values
│   ├── trading.log         # System logs
│   └── llm_logs/           # AI decision logs
└── .github/
    └── workflows/
        └── ci.yml          # Continuous integration
```

## 🧪 Testing

Run the full test suite:

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=. --cov-report=html

# Run specific test file
pytest tests/test_utils.py -v

# Run linting
flake8 .

# Run type checking
mypy .
```

## 📈 Performance Analysis

The system generates several output files for analysis:

### Trade Logs (`data/trades.csv`)
- Timestamp, symbol, action (buy/sell), price, quantity
- Position size percentage, stop-loss level, decision reason

### Equity Curve (`data/backtest_equity.csv`)
- Daily portfolio value, cash balance, position values
- Used for calculating performance metrics

### Performance Visualization
```bash
# Generate plots and statistics
python notebooks/plot_performance.py

# Custom data file
python notebooks/plot_performance.py --data-file data/my_backtest.csv
```

**Key Metrics Calculated:**
- Total and annualized returns
- Sharpe ratio (risk-adjusted returns)
- Maximum drawdown
- Daily/annual volatility
- Win rate and trade statistics

## ⚠️ Safety and Risk Management

### Built-in Safety Features
1. **Default Safety Mode**: AI and live trading disabled by default
2. **Position Limits**: Automatic enforcement of maximum position sizes
3. **Daily Loss Limits**: Emergency stop if daily losses exceed threshold
4. **Live Trading Guards**: Multiple checks required for real money trading
5. **API Key Security**: Keys stored in environment variables only

### Best Practices
1. **Start with Backtesting**: Always test strategies historically first
2. **Use Paper Trading**: Simulate live trading before risking real money
3. **Small Position Sizes**: Start with tiny positions even in live mode
4. **Monitor Closely**: Keep logs and review all trades
5. **Regular Backups**: Save configuration and important data

### Risk Disclosures
- **Market Risk**: Stock prices can go up or down
- **Technology Risk**: Software bugs could cause unexpected trades
- **API Risk**: Third-party services may fail or change
- **Model Risk**: AI decisions may be poor or inconsistent

## 🔧 Development

### Contributing
1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Add tests for new functionality
5. Run the test suite (`pytest`)
6. Commit your changes (`git commit -m 'Add amazing feature'`)
7. Push to the branch (`git push origin feature/amazing-feature`)
8. Open a Pull Request

### Code Style
- Follow PEP 8 style guidelines
- Use type hints where possible
- Add docstrings to all functions
- Maintain test coverage above 80%

## 📚 Dependencies

### Core Dependencies
- `pandas`: Data manipulation and analysis
- `numpy`: Numerical computing
- `yfinance`: Market data retrieval
- `openai`: AI decision integration
- `alpaca-trade-api`: Broker integration
- `jsonschema`: JSON validation

### Development Dependencies
- `pytest`: Testing framework
- `flake8`: Code linting
- `mypy`: Type checking
- `black`: Code formatting

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## ⚡ Changelog

### v2.0.0 (Current)
- **NEW**: Production-ready architecture with comprehensive testing
- **NEW**: Enhanced OpenAI integration with retry logic and validation
- **NEW**: Full Alpaca broker integration with simulation mode
- **NEW**: Advanced risk management and position sizing
- **NEW**: Comprehensive backtesting with realistic transaction costs
- **NEW**: Performance analytics and visualization tools
- **NEW**: CI/CD pipeline with GitHub Actions
- **IMPROVED**: Configuration system with extensive documentation
- **IMPROVED**: Error handling and logging throughout system
- **SECURITY**: Environment variable-based credential management

### v1.0.0 (Original)
- Basic scaffold with simple rule-based trading
- Minimal OpenAI integration
- Basic Alpaca skeleton
- Simple backtesting functionality

## 🆘 Support and Troubleshooting

### Common Issues

**ImportError: No module named 'xxx'**
```bash
pip install -r requirements.txt
```

**OpenAI API errors**
- Verify `OPENAI_API_KEY` environment variable is set
- Check API key has sufficient credits
- Review `data/llm_logs/` for detailed error messages

**Alpaca connection issues**
- Confirm API credentials are correct
- Verify using paper trading URL for testing
- Check Alpaca status page for service issues

**No market data**
- Verify internet connection
- Check if symbols are valid and actively traded
- Try different date ranges for backtesting

### Getting Help
1. Check the [Issues](../../issues) page for known problems
2. Review log files in `data/` directory for error details
3. Ensure all environment variables are properly set
4. Verify configuration file syntax with `python -c "import yaml; yaml.safe_load(open('config.yaml'))"`

---

**Disclaimer**: This software is for educational and research purposes only. Past performance does not guarantee future results. Always consult with financial professionals before making investment decisions.

