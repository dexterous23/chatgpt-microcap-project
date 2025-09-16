#!/usr/bin/env python3
"""
Enhanced ChatGPT Micro-Cap Trading System
Main orchestrator with comprehensive backtesting, paper trading, and live trading modes
"""

import argparse
import yaml
import os
import sys
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any, Optional

import yfinance as yf
import pandas as pd
from openai import OpenAI

from utils import (
    now_ts, write_equity_log, calculate_performance_metrics,
    max_daily_loss_check, calculate_portfolio_nav
)
from strategy import run_day
from broker_adapter import BrokerAdapter

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('data/trading.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def load_config() -> Dict[str, Any]:
    """Load configuration from config.yaml or config.yaml.example"""
    config_path = Path('config.yaml')
    if config_path.exists():
        logger.info("Loading config from config.yaml")
        with open(config_path) as f:
            return yaml.safe_load(f)
    
    example_path = Path('config.yaml.example')
    if example_path.exists():
        logger.warning("config.yaml not found, using config.yaml.example")
        with open(example_path) as f:
            return yaml.safe_load(f)
    
    raise FileNotFoundError("Neither config.yaml nor config.yaml.example found")

def load_symbols_from_file(filepath: str) -> List[str]:
    """Load symbols from CSV file"""
    try:
        df = pd.read_csv(filepath)
        # Assume first column contains symbols
        symbols = df.iloc[:, 0].tolist()
        logger.info(f"Loaded {len(symbols)} symbols from {filepath}")
        return symbols
    except Exception as e:
        logger.error(f"Failed to load symbols from {filepath}: {e}")
        return []

def fetch_market_data(symbols: List[str], date: Optional[str] = None, 
                     lookback_days: int = 5) -> Dict[str, Dict[str, float]]:
    """
    Fetch market data for symbols
    
    Args:
        symbols: List of stock symbols
        date: Specific date for backtest (YYYY-MM-DD), or None for latest
        lookback_days: Days to look back for calculating percentage change
        
    Returns:
        Dict with symbol -> {price, recent_pct_change, avg_vol}
    """
    market_data = {}
    
    for symbol in symbols:
        try:
            if date:
                # Backtest mode - get historical data
                end_date = datetime.strptime(date, '%Y-%m-%d')
                start_date = end_date - timedelta(days=lookback_days + 5)  # Extra buffer
                
                data = yf.download(
                    symbol, 
                    start=start_date.strftime('%Y-%m-%d'),
                    end=(end_date + timedelta(days=1)).strftime('%Y-%m-%d'),
                    progress=False
                )
                
                if data.empty:
                    logger.warning(f"No data for {symbol} on {date}")
                    continue
                
                # Use adjusted close for better accuracy
                # Handle both single and multi-level column names
                if 'Adj Close' in data.columns:
                    close_prices = data['Adj Close'].dropna()
                    volumes = data['Volume'].dropna()
                else:
                    # For single symbol, yfinance returns simple column names
                    close_prices = data['Close'].dropna()
                    volumes = data['Volume'].dropna()
                
                if len(close_prices) == 0:
                    continue
                    
                current_price = float(close_prices.iloc[-1])
                
                # Calculate percentage change over lookback period
                if len(close_prices) > 1:
                    old_price = float(close_prices.iloc[0])
                    pct_change = (current_price - old_price) / old_price if old_price else 0.0
                else:
                    pct_change = 0.0
                
                avg_volume = int(volumes.mean()) if len(volumes) > 0 else 0
                
            else:
                # Live/paper mode - get recent data
                ticker = yf.Ticker(symbol)
                hist = ticker.history(period=f"{lookback_days}d")
                
                if hist.empty:
                    logger.warning(f"No recent data for {symbol}")
                    continue
                
                current_price = float(hist['Close'].iloc[-1])
                
                if len(hist) > 1:
                    old_price = float(hist['Close'].iloc[0])
                    pct_change = (current_price - old_price) / old_price if old_price else 0.0
                else:
                    pct_change = 0.0
                
                avg_volume = int(hist['Volume'].mean())
            
            market_data[symbol] = {
                'price': current_price,
                'recent_pct_change': pct_change,
                'avg_vol': avg_volume
            }
            
        except Exception as e:
            logger.error(f"Failed to fetch data for {symbol}: {e}")
            continue
    
    logger.info(f"Fetched market data for {len(market_data)} symbols")
    return market_data

def run_backtest(symbols: List[str], start_date: str, end_date: str, 
                config: Dict[str, Any], openai_client: Optional[OpenAI] = None) -> Dict[str, float]:
    """
    Run comprehensive backtest with performance metrics
    
    Args:
        symbols: List of symbols to trade
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD)
        config: Configuration dictionary
        openai_client: Optional OpenAI client
        
    Returns:
        Dictionary of performance metrics
    """
    logger.info(f"Starting backtest from {start_date} to {end_date}")
    
    # Initialize portfolio
    starting_cash = config['funds']['starting_cash']
    portfolio = {'cash': starting_cash, 'positions': {}}
    portfolio_history = []
    
    # Generate trading dates (business days only)
    start_dt = datetime.strptime(start_date, '%Y-%m-%d')
    end_dt = datetime.strptime(end_date, '%Y-%m-%d')
    
    trading_dates = pd.bdate_range(start=start_dt, end=end_dt)
    
    total_days = len(trading_dates)
    logger.info(f"Backtesting over {total_days} trading days")
    
    for i, current_date in enumerate(trading_dates):
        date_str = current_date.strftime('%Y-%m-%d')
        
        try:
            # Check daily loss limit
            if max_daily_loss_check(portfolio_history, config):
                logger.error(f"Daily loss limit exceeded on {date_str}, stopping backtest")
                break
            
            # Fetch market data for this date
            market_data = fetch_market_data(symbols, date_str)
            
            if not market_data:
                logger.warning(f"No market data for {date_str}, skipping")
                continue
            
            # Run trading strategy
            trades = run_day(symbols, market_data, portfolio, config, openai_client=openai_client)
            
            # Calculate portfolio value
            position_values = {}
            for symbol, qty in portfolio.get('positions', {}).items():
                if symbol in market_data:
                    position_values[symbol] = qty * market_data[symbol]['price']
                else:
                    position_values[symbol] = 0
            
            nav = calculate_portfolio_nav(
                portfolio['cash'], 
                portfolio.get('positions', {}), 
                {s: data['price'] for s, data in market_data.items()}
            )
            
            # Log daily equity
            write_equity_log(date_str, portfolio['cash'], portfolio.get('positions', {}), 
                           position_values, nav)
            
            # Store for daily loss check
            portfolio_history.append({
                'date': date_str,
                'nav': nav,
                'cash': portfolio['cash'],
                'positions': portfolio.get('positions', {}).copy()
            })
            
            if (i + 1) % 50 == 0:
                logger.info(f"Progress: {i + 1}/{total_days} days, NAV: ${nav:.2f}")
                
        except Exception as e:
            logger.error(f"Error on {date_str}: {e}")
            continue
    
    # Calculate final performance metrics
    try:
        equity_df = pd.read_csv('data/backtest_equity.csv')
        equity_df['date'] = pd.to_datetime(equity_df['date'])
        metrics = calculate_performance_metrics(equity_df)
        
        final_nav = portfolio_history[-1]['nav'] if portfolio_history else starting_cash
        
        logger.info("=" * 50)
        logger.info("BACKTEST RESULTS")
        logger.info("=" * 50)
        logger.info(f"Starting Capital: ${starting_cash:,.2f}")
        logger.info(f"Final NAV: ${final_nav:,.2f}")
        logger.info(f"Total Return: {metrics.get('total_return', 0):.2%}")
        logger.info(f"Annualized Return: {metrics.get('annualized_return', 0):.2%}")
        logger.info(f"Max Drawdown: {metrics.get('max_drawdown', 0):.2%}")
        logger.info(f"Sharpe Ratio: {metrics.get('sharpe_ratio', 0):.2f}")
        logger.info(f"Volatility (Annual): {metrics.get('annualized_volatility', 0):.2%}")
        logger.info(f"Trading Days: {metrics.get('num_trading_days', 0)}")
        logger.info("=" * 50)
        
        return metrics
        
    except Exception as e:
        logger.error(f"Failed to calculate performance metrics: {e}")
        return {}

def run_paper_trading(symbols: List[str], config: Dict[str, Any], 
                     broker: Optional[BrokerAdapter] = None,
                     openai_client: Optional[OpenAI] = None) -> List[tuple]:
    """Run paper trading with latest market data"""
    logger.info("Starting paper trading mode")
    
    # Initialize portfolio from broker or config
    if broker and hasattr(broker, 'sim_account'):
        portfolio = {
            'cash': broker.sim_account.cash,
            'positions': broker.sim_account.get_all_positions()
        }
    else:
        portfolio = {
            'cash': config['funds']['starting_cash'],
            'positions': {}
        }
    
    # Fetch latest market data
    market_data = fetch_market_data(symbols)
    
    if not market_data:
        logger.error("No market data available for paper trading")
        return []
    
    # Run trading strategy
    trades = run_day(symbols, market_data, portfolio, config, broker, openai_client)
    
    logger.info(f"Paper trading completed. Executed {len(trades)} trades")
    for symbol, action, qty in trades:
        logger.info(f"  {action.upper()}: {qty} shares of {symbol}")
    
    return trades

def run_live_trading(symbols: List[str], config: Dict[str, Any], 
                    broker: BrokerAdapter, openai_client: Optional[OpenAI] = None) -> List[tuple]:
    """Run live trading (requires explicit environment variable)"""
    
    # Safety checks for live trading
    if not os.getenv('ENABLE_LIVE'):
        raise ValueError("Live trading requires ENABLE_LIVE=true environment variable")
    
    if config.get('broker', {}).get('paper', True):
        raise ValueError("Live trading requires broker.paper=false in config")
    
    if config.get('broker', {}).get('provider') != 'alpaca':
        raise ValueError("Live trading currently only supports Alpaca")
    
    logger.warning("LIVE TRADING MODE ACTIVE - REAL MONEY AT RISK")
    logger.info("Starting live trading mode")
    
    # Get current portfolio from broker
    try:
        cash = broker.get_cash()
        positions = broker.get_positions()
        portfolio = {'cash': cash, 'positions': positions}
        
        logger.info(f"Current portfolio: ${cash:.2f} cash, {len(positions)} positions")
        
    except Exception as e:
        logger.error(f"Failed to get portfolio from broker: {e}")
        return []
    
    # Fetch latest market data
    market_data = fetch_market_data(symbols)
    
    if not market_data:
        logger.error("No market data available for live trading")
        return []
    
    # Run trading strategy
    trades = run_day(symbols, market_data, portfolio, config, broker, openai_client)
    
    logger.info(f"Live trading completed. Executed {len(trades)} trades")
    return trades

def setup_openai_client(config: Dict[str, Any]) -> Optional[OpenAI]:
    """Setup OpenAI client if configured"""
    openai_config = config.get('openai', {})
    
    if not openai_config.get('use_openai', False):
        logger.info("OpenAI integration disabled")
        return None
    
    api_key = os.getenv(openai_config.get('api_key_env', 'OPENAI_API_KEY'))
    if not api_key:
        logger.warning("OpenAI API key not found, falling back to rule-based decisions")
        return None
    
    try:
        client = OpenAI(api_key=api_key)
        logger.info("OpenAI client initialized successfully")
        return client
    except Exception as e:
        logger.error(f"Failed to initialize OpenAI client: {e}")
        return None

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="ChatGPT Micro-Cap Trading System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Backtest on AAPL and MSFT
  python main.py --mode backtest --start 2023-01-01 --end 2023-03-31 --symbols AAPL MSFT
  
  # Paper trading with symbols from file
  python main.py --mode paper --symbols-file watchlist.csv
  
  # Live trading (requires ENABLE_LIVE=true)
  ENABLE_LIVE=true python main.py --mode live --symbols AAPL MSFT
        """
    )
    
    parser.add_argument('--mode', 
                       choices=['backtest', 'paper', 'live'], 
                       default='backtest',
                       help='Trading mode')
    
    parser.add_argument('--start', 
                       help='Start date for backtest (YYYY-MM-DD)')
    
    parser.add_argument('--end', 
                       help='End date for backtest (YYYY-MM-DD)')
    
    parser.add_argument('--symbols', 
                       nargs='+', 
                       default=['AAPL'],
                       help='Stock symbols to trade')
    
    parser.add_argument('--symbols-file', 
                       help='CSV file containing symbols to trade')
    
    parser.add_argument('--asof', 
                       help='Single date for analysis (YYYY-MM-DD)')
    
    args = parser.parse_args()
    
    try:
        # Load configuration
        config = load_config()
        
        # Determine symbols
        if args.symbols_file:
            symbols = load_symbols_from_file(args.symbols_file)
            if not symbols:
                logger.error("No symbols loaded from file")
                sys.exit(1)
        else:
            symbols = args.symbols
        
        logger.info(f"Trading symbols: {symbols}")
        
        # Setup OpenAI client
        openai_client = setup_openai_client(config)
        
        # Setup broker
        broker = None
        broker_config = config.get('broker', {})
        if broker_config.get('provider') in ['alpaca', 'none']:
            try:
                broker = BrokerAdapter(broker_config)
                logger.info(f"Broker initialized: {broker_config.get('provider')}")
            except Exception as e:
                logger.error(f"Failed to initialize broker: {e}")
                if args.mode == 'live':
                    sys.exit(1)
        
        # Run trading mode
        if args.mode == 'backtest':
            if not args.start or not args.end:
                logger.error("Backtest mode requires --start and --end dates")
                sys.exit(1)
            
            metrics = run_backtest(symbols, args.start, args.end, config, openai_client)
            
        elif args.mode == 'paper':
            trades = run_paper_trading(symbols, config, broker, openai_client)
            
        elif args.mode == 'live':
            if not broker:
                logger.error("Live mode requires valid broker configuration")
                sys.exit(1)
            trades = run_live_trading(symbols, config, broker, openai_client)
        
        logger.info("Trading session completed successfully")
        
    except KeyboardInterrupt:
        logger.info("Trading session interrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Trading session failed: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()
