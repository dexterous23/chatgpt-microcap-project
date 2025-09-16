#!/usr/bin/env python3
"""
Performance plotting script for ChatGPT Micro-Cap Trading System
Reads backtest_equity.csv and generates equity curve and drawdown plots
"""

import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path
import numpy as np
import argparse
from datetime import datetime

def load_backtest_data(filepath: str = 'data/backtest_equity.csv') -> pd.DataFrame:
    """Load backtest equity data"""
    try:
        df = pd.read_csv(filepath)
        df['date'] = pd.to_datetime(df['date'])
        df = df.sort_values('date').reset_index(drop=True)
        return df
    except FileNotFoundError:
        print(f"File not found: {filepath}")
        print("Run a backtest first to generate equity data")
        return pd.DataFrame()
    except Exception as e:
        print(f"Error loading data: {e}")
        return pd.DataFrame()

def calculate_drawdown(equity_series: pd.Series) -> pd.Series:
    """Calculate drawdown from equity curve"""
    peak = equity_series.expanding().max()
    drawdown = (equity_series - peak) / peak
    return drawdown

def plot_equity_curve(df: pd.DataFrame, save_path: str = None) -> None:
    """Plot equity curve with key statistics"""
    if df.empty:
        return
    
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 10), 
                                   gridspec_kw={'height_ratios': [3, 1]})
    
    # Equity curve
    ax1.plot(df['date'], df['nav'], linewidth=2, color='steelblue', label='Portfolio NAV')
    ax1.axhline(y=df['nav'].iloc[0], color='gray', linestyle='--', alpha=0.7, label='Starting Capital')
    
    ax1.set_title('Portfolio Equity Curve', fontsize=16, fontweight='bold')
    ax1.set_ylabel('Net Asset Value ($)', fontsize=12)
    ax1.grid(True, alpha=0.3)
    ax1.legend()
    
    # Format x-axis
    ax1.xaxis.set_major_locator(mdates.MonthLocator())
    ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    ax1.xaxis.set_minor_locator(mdates.WeekdayLocator())
    
    # Drawdown
    drawdown = calculate_drawdown(df['nav'])
    ax2.fill_between(df['date'], drawdown * 100, 0, alpha=0.3, color='red')
    ax2.plot(df['date'], drawdown * 100, color='red', linewidth=1)
    
    ax2.set_title('Drawdown', fontsize=14)
    ax2.set_ylabel('Drawdown (%)', fontsize=12)
    ax2.set_xlabel('Date', fontsize=12)
    ax2.grid(True, alpha=0.3)
    
    # Format x-axis for drawdown plot
    ax2.xaxis.set_major_locator(mdates.MonthLocator())
    ax2.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
    ax2.xaxis.set_minor_locator(mdates.WeekdayLocator())
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"Plot saved to: {save_path}")
    
    plt.show()

def plot_returns_distribution(df: pd.DataFrame, save_path: str = None) -> None:
    """Plot distribution of daily returns"""
    if df.empty or len(df) < 2:
        return
    
    # Calculate daily returns
    df['returns'] = df['nav'].pct_change()
    returns = df['returns'].dropna() * 100  # Convert to percentage
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    
    # Histogram
    ax1.hist(returns, bins=30, alpha=0.7, color='steelblue', edgecolor='black')
    ax1.axvline(returns.mean(), color='red', linestyle='--', 
                label=f'Mean: {returns.mean():.2f}%')
    ax1.axvline(returns.median(), color='orange', linestyle='--', 
                label=f'Median: {returns.median():.2f}%')
    
    ax1.set_title('Daily Returns Distribution', fontsize=14, fontweight='bold')
    ax1.set_xlabel('Daily Return (%)', fontsize=12)
    ax1.set_ylabel('Frequency', fontsize=12)
    ax1.legend()
    ax1.grid(True, alpha=0.3)
    
    # Q-Q plot to check normality
    from scipy import stats
    stats.probplot(returns, dist="norm", plot=ax2)
    ax2.set_title('Q-Q Plot (Normal Distribution)', fontsize=14, fontweight='bold')
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    
    if save_path:
        plt.savefig(save_path, dpi=300, bbox_inches='tight')
        print(f"Returns plot saved to: {save_path}")
    
    plt.show()

def print_performance_summary(df: pd.DataFrame) -> None:
    """Print comprehensive performance summary"""
    if df.empty:
        return
    
    starting_value = df['nav'].iloc[0]
    ending_value = df['nav'].iloc[-1]
    total_return = (ending_value / starting_value) - 1
    
    # Calculate returns for additional metrics
    df['returns'] = df['nav'].pct_change()
    returns = df['returns'].dropna()
    
    # Annualized metrics (assuming daily data)
    trading_days = len(returns)
    years = trading_days / 252
    annualized_return = (1 + total_return) ** (1/years) - 1 if years > 0 else 0
    
    daily_vol = returns.std()
    annualized_vol = daily_vol * np.sqrt(252)
    
    sharpe_ratio = annualized_return / annualized_vol if annualized_vol > 0 else 0
    
    # Drawdown
    drawdown = calculate_drawdown(df['nav'])
    max_drawdown = drawdown.min()
    
    # Win rate
    positive_days = (returns > 0).sum()
    win_rate = positive_days / len(returns) if len(returns) > 0 else 0
    
    print("\n" + "="*60)
    print("PERFORMANCE SUMMARY")
    print("="*60)
    print(f"Period: {df['date'].iloc[0].strftime('%Y-%m-%d')} to {df['date'].iloc[-1].strftime('%Y-%m-%d')}")
    print(f"Trading Days: {trading_days}")
    print(f"Years: {years:.2f}")
    print()
    print("RETURNS:")
    print(f"  Starting Capital: ${starting_value:,.2f}")
    print(f"  Ending Value: ${ending_value:,.2f}")
    print(f"  Total Return: {total_return:.2%}")
    print(f"  Annualized Return: {annualized_return:.2%}")
    print()
    print("RISK METRICS:")
    print(f"  Daily Volatility: {daily_vol:.4f} ({daily_vol*100:.2f}%)")
    print(f"  Annualized Volatility: {annualized_vol:.2%}")
    print(f"  Maximum Drawdown: {max_drawdown:.2%}")
    print(f"  Sharpe Ratio: {sharpe_ratio:.2f}")
    print()
    print("TRADING STATISTICS:")
    print(f"  Win Rate (Daily): {win_rate:.2%}")
    print(f"  Best Day: {returns.max():.2%}")
    print(f"  Worst Day: {returns.min():.2%}")
    print(f"  Average Daily Return: {returns.mean():.4f} ({returns.mean()*100:.3f}%)")
    print("="*60)

def main():
    parser = argparse.ArgumentParser(description="Plot backtest performance")
    parser.add_argument('--data-file', default='data/backtest_equity.csv',
                       help='Path to backtest equity CSV file')
    parser.add_argument('--save-dir', default='data/',
                       help='Directory to save plots')
    parser.add_argument('--show-plots', action='store_true', default=True,
                       help='Show interactive plots')
    
    args = parser.parse_args()
    
    # Load data
    df = load_backtest_data(args.data_file)
    if df.empty:
        return
    
    # Create save directory
    save_dir = Path(args.save_dir)
    save_dir.mkdir(exist_ok=True)
    
    # Generate timestamp for file names
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    # Print summary
    print_performance_summary(df)
    
    # Plot equity curve
    equity_save_path = save_dir / f'equity_curve_{timestamp}.png' if args.save_dir else None
    plot_equity_curve(df, equity_save_path)
    
    # Plot returns distribution
    returns_save_path = save_dir / f'returns_distribution_{timestamp}.png' if args.save_dir else None
    plot_returns_distribution(df, returns_save_path)
    
    print(f"\nAnalysis complete. Data points: {len(df)}")

if __name__ == '__main__':
    main()
