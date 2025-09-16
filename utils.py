import os
import csv
import datetime
import json
import logging
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)

DATA_DIR = Path('data')
DATA_DIR.mkdir(exist_ok=True)

def write_trade_log(row, fname='data/trades.csv'):
    """Write trade to CSV log"""
    header = ['timestamp','symbol','action','price','qty','size_pct','stop_loss_pct','reason']
    write_csv_row(fname, header, row)

def write_csv_row(fname, header, row):
    """Write a single row to CSV file"""
    exists = Path(fname).exists()
    with open(fname, 'a', newline='') as f:
        writer = csv.writer(f)
        if not exists:
            writer.writerow(header)
        writer.writerow(row)

def write_equity_log(date: str, cash: float, positions: Dict[str, int], 
                    position_values: Dict[str, float], nav: float, fname='data/backtest_equity.csv'):
    """Write daily equity snapshot to CSV"""
    header = ['date', 'cash', 'positions_value', 'nav', 'positions_json']
    positions_value = sum(position_values.values())
    positions_json = json.dumps(positions)
    row = [date, cash, positions_value, nav, positions_json]
    write_csv_row(fname, header, row)

def now_ts():
    """Get current timestamp as ISO string"""
    return datetime.datetime.utcnow().isoformat()

# Risk Management Functions

def calculate_qty_from_size_pct(size_pct: float, cash: float, price: float) -> int:
    """Calculate quantity to buy based on size percentage and available cash"""
    if price <= 0:
        return 0
    invest_amount = cash * size_pct
    qty = int(invest_amount // price)
    return max(0, qty)

def enforce_position_limits(decision: Dict[str, Any], portfolio: Dict[str, Any], 
                          config: Dict[str, Any]) -> Tuple[Dict[str, Any], str]:
    """
    Enforce position size limits and return modified decision with reason for any override
    
    Args:
        decision: Original trading decision
        portfolio: Current portfolio state
        config: Configuration with risk limits
        
    Returns:
        Tuple of (modified_decision, override_reason)
    """
    override_reason = ""
    modified_decision = decision.copy()
    
    # Get risk limits from config
    max_position_pct = config.get('funds', {}).get('max_position_pct', 0.10)
    max_total_exposure_pct = config.get('funds', {}).get('max_total_exposure_pct', 0.20)
    
    symbol = decision.get('symbol')
    action = decision.get('action')
    size_pct = decision.get('size_pct', 0)
    
    if action == 'buy' and size_pct > 0:
        # Check individual position limit
        if size_pct > max_position_pct:
            modified_decision['size_pct'] = max_position_pct
            override_reason = f"Position size reduced from {size_pct:.1%} to {max_position_pct:.1%} (max position limit)"
            logger.warning(f"Position limit override for {symbol}: {override_reason}")
        
        # Check total exposure limit
        current_positions_value = sum([
            pos_qty * price for symbol_pos, pos_qty in portfolio.get('positions', {}).items()
            for price in [get_current_price(symbol_pos)] if price is not None
        ])
        
        cash = portfolio.get('cash', 0)
        total_portfolio_value = cash + current_positions_value
        
        if total_portfolio_value > 0:
            current_exposure_pct = current_positions_value / total_portfolio_value
            new_investment = cash * modified_decision['size_pct']
            new_exposure_pct = (current_positions_value + new_investment) / total_portfolio_value
            
            if new_exposure_pct > max_total_exposure_pct:
                # Reduce size to stay within total exposure limit
                max_new_investment = (max_total_exposure_pct * total_portfolio_value) - current_positions_value
                if max_new_investment > 0:
                    max_size_pct = max_new_investment / cash
                    modified_decision['size_pct'] = max(0, max_size_pct)
                    override_reason += f" Total exposure limit: reduced to {max_size_pct:.1%}"
                else:
                    modified_decision['action'] = 'hold'
                    modified_decision['size_pct'] = 0
                    override_reason = "Position blocked: would exceed total exposure limit"
                logger.warning(f"Exposure limit override for {symbol}: {override_reason}")
    
    elif action == 'sell':
        # For sells, ensure we don't sell more than we own
        current_position = portfolio.get('positions', {}).get(symbol, 0)
        if current_position == 0:
            modified_decision['action'] = 'hold'
            modified_decision['size_pct'] = 0
            override_reason = "Sell blocked: no position in symbol"
        elif size_pct > 1.0:
            modified_decision['size_pct'] = 1.0
            override_reason = "Sell size capped at 100% of position"
    
    return modified_decision, override_reason

def max_daily_loss_check(portfolio_history: List[Dict[str, Any]], config: Dict[str, Any]) -> bool:
    """
    Check if daily loss limit has been exceeded
    
    Args:
        portfolio_history: List of daily portfolio snapshots
        config: Configuration with risk limits
        
    Returns:
        True if kill switch should be triggered
    """
    if len(portfolio_history) < 2:
        return False
        
    max_daily_loss_pct = config.get('risk', {}).get('max_daily_loss_pct', 0.10)
    
    # Compare today's NAV with yesterday's
    today_nav = portfolio_history[-1].get('nav', 0)
    yesterday_nav = portfolio_history[-2].get('nav', 0)
    
    if yesterday_nav <= 0:
        return False
        
    daily_pnl_pct = (today_nav - yesterday_nav) / yesterday_nav
    
    if daily_pnl_pct < -max_daily_loss_pct:
        logger.error(f"Daily loss limit exceeded: {daily_pnl_pct:.1%} > {max_daily_loss_pct:.1%}")
        return True
        
    return False

def calculate_portfolio_nav(cash: float, positions: Dict[str, int], prices: Dict[str, float]) -> float:
    """Calculate Net Asset Value of portfolio"""
    positions_value = sum([
        qty * prices.get(symbol, 0) for symbol, qty in positions.items()
    ])
    return cash + positions_value

def get_current_price(symbol: str) -> Optional[float]:
    """Get current price for a symbol (placeholder - would integrate with market data)"""
    # This would integrate with your market data provider
    # For now, return None to indicate price not available
    return None

# Performance Metrics Functions

def calculate_performance_metrics(equity_df: pd.DataFrame) -> Dict[str, float]:
    """
    Calculate comprehensive performance metrics from equity curve
    
    Args:
        equity_df: DataFrame with 'date' and 'nav' columns
        
    Returns:
        Dictionary of performance metrics
    """
    if len(equity_df) < 2:
        return {}
        
    # Ensure we have required columns
    if 'nav' not in equity_df.columns:
        return {}
        
    # Calculate returns
    equity_df = equity_df.sort_values('date').reset_index(drop=True)
    equity_df['returns'] = equity_df['nav'].pct_change()
    
    # Remove NaN values
    returns = equity_df['returns'].dropna()
    
    if len(returns) == 0:
        return {}
    
    # Basic metrics
    total_return = (equity_df['nav'].iloc[-1] / equity_df['nav'].iloc[0]) - 1
    
    # Assume daily data for annualization
    trading_days_per_year = 252
    num_periods = len(returns)
    annualized_return = (1 + total_return) ** (trading_days_per_year / num_periods) - 1
    
    # Volatility
    daily_vol = returns.std()
    annualized_vol = daily_vol * np.sqrt(trading_days_per_year)
    
    # Sharpe ratio (assuming 0% risk-free rate)
    sharpe_ratio = annualized_return / annualized_vol if annualized_vol > 0 else 0
    
    # Maximum drawdown
    equity_df['peak'] = equity_df['nav'].expanding().max()
    equity_df['drawdown'] = (equity_df['nav'] - equity_df['peak']) / equity_df['peak']
    max_drawdown = equity_df['drawdown'].min()
    
    # Win rate and other trade metrics would require trade-level data
    
    return {
        'total_return': total_return,
        'annualized_return': annualized_return,
        'daily_volatility': daily_vol,
        'annualized_volatility': annualized_vol,
        'sharpe_ratio': sharpe_ratio,
        'max_drawdown': max_drawdown,
        'num_trading_days': num_periods
    }

def apply_transaction_costs(price: float, qty: int, side: str, 
                          slippage_pct: float = 0.002, commission: float = 1.0) -> Tuple[float, float]:
    """
    Apply slippage and commission to a trade
    
    Args:
        price: Market price
        qty: Quantity
        side: 'buy' or 'sell'
        slippage_pct: Slippage percentage per trade
        commission: Fixed commission per trade
        
    Returns:
        Tuple of (adjusted_price, total_cost_including_commission)
    """
    # Apply slippage
    if side == 'buy':
        adjusted_price = price * (1 + slippage_pct)
    else:
        adjusted_price = price * (1 - slippage_pct)
    
    # Calculate total cost including commission
    trade_value = adjusted_price * qty
    if side == 'buy':
        total_cost = trade_value + commission
    else:
        total_cost = trade_value - commission
        
    return adjusted_price, total_cost
