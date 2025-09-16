#!/usr/bin/env python3
"""
Daily AI Trading Script
Run this every trading day to get AI recommendations and execute trades

Usage:
    python daily_trading_script.py --symbols AAPL MSFT GOOGL
    python daily_trading_script.py --symbols-file my_watchlist.csv
"""

import argparse
import subprocess
import sys
from datetime import datetime

def run_daily_ai_trading(symbols=None, symbols_file=None):
    """Run daily AI trading analysis and execution"""
    
    print("🤖 " + "="*60)
    print("     ChatGPT Micro-Cap Trading - Daily Analysis")
    print("🤖 " + "="*60)
    print(f"📅 Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Prepare command
    cmd = ["python", "main.py", "--mode", "paper"]
    
    if symbols_file:
        cmd.extend(["--symbols-file", symbols_file])
        print(f"📈 Loading symbols from: {symbols_file}")
    elif symbols:
        cmd.extend(["--symbols"] + symbols)
        print(f"📈 Trading symbols: {', '.join(symbols)}")
    else:
        cmd.extend(["--symbols", "AAPL", "MSFT", "GOOGL"])  # Default symbols
        print("📈 Using default symbols: AAPL, MSFT, GOOGL")
    
    print("\n🔍 Fetching market data and AI analysis...")
    print("-" * 60)
    
    # Run the trading system
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        
        # Print the output
        print(result.stdout)
        
        if result.stderr:
            print("⚠️  Warnings:")
            print(result.stderr)
            
        print("\n✅ Daily trading analysis completed!")
        print("\n📊 Check these files for results:")
        print("   • data/trades.csv        - Trade history")
        print("   • data/trading.log       - System logs")
        print("   • data/llm_logs/         - AI decision logs")
        
        print("\n🎯 To generate performance charts:")
        print("   python notebooks/plot_performance.py")
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Error running trading system: {e}")
        print(f"Output: {e.stdout}")
        print(f"Error: {e.stderr}")
        sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="Daily AI Trading Runner")
    parser.add_argument('--symbols', nargs='+', help='Stock symbols to trade')
    parser.add_argument('--symbols-file', help='CSV file with symbols')
    
    args = parser.parse_args()
    
    if not args.symbols and not args.symbols_file:
        print("Using default symbols (AAPL, MSFT, GOOGL)")
        print("Tip: Use --symbols AAPL MSFT or --symbols-file watchlist.csv")
    
    run_daily_ai_trading(args.symbols, args.symbols_file)

if __name__ == "__main__":
    main()
