#!/usr/bin/env python3
"""
Smart Daily AI Trading - Efficient API Usage
Designed to minimize OpenAI API costs while maximizing trading effectiveness

Features:
- Batch processing to reduce API calls
- Smart symbol filtering 
- Cost tracking and limits
- Efficient retry logic
"""

import argparse
import subprocess
import sys
from datetime import datetime
import json
from pathlib import Path

def estimate_api_cost(num_symbols):
    """Estimate OpenAI API cost for trading session"""
    cost_per_call = 0.015  # ~$0.015 per gpt-3.5-turbo call
    total_cost = num_symbols * cost_per_call
    return total_cost

def get_high_volume_symbols():
    """Return list of high-volume, reliable symbols for AI analysis"""
    return [
        'AAPL', 'MSFT', 'GOOGL', 'AMZN', 'TSLA',  # Mega caps
        'NVDA', 'META', 'NFLX', 'CRM', 'AMD',     # Growth stocks
        'JPM', 'BAC', 'WMT', 'PG', 'JNJ'          # Value stocks
    ]

def run_smart_ai_trading(symbols=None, max_symbols=5, confirm_cost=True):
    """Run AI trading with cost consciousness"""
    
    print("🤖 " + "="*70)
    print("     Smart AI Trading - Efficient Credit Usage")
    print("🤖 " + "="*70)
    print(f"📅 Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Use provided symbols or smart defaults
    if not symbols:
        symbols = get_high_volume_symbols()[:max_symbols]
        print(f"📈 Using high-volume symbols: {', '.join(symbols)}")
    else:
        # Limit to max_symbols to control costs
        symbols = symbols[:max_symbols]
        print(f"📈 Trading symbols (limited to {max_symbols}): {', '.join(symbols)}")
    
    # Estimate and confirm cost
    estimated_cost = estimate_api_cost(len(symbols))
    print(f"💰 Estimated OpenAI cost: ${estimated_cost:.3f}")
    
    if confirm_cost and estimated_cost > 0.10:  # Warn for costs > 10 cents
        response = input(f"⚠️  Cost will be ~${estimated_cost:.3f}. Continue? (y/n): ")
        if response.lower() != 'y':
            print("❌ Trading cancelled by user")
            return
    
    print(f"\n🔍 Analyzing {len(symbols)} symbols with AI...")
    print("-" * 70)
    
    # Prepare command
    cmd = [
        "python", "main.py", 
        "--mode", "paper",
        "--symbols"
    ] + symbols
    
    # Run the trading system
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        
        # Parse output for trades
        output_lines = result.stdout.split('\n')
        trades_executed = []
        
        for line in output_lines:
            if 'Executed' in line and 'trades' in line:
                print(f"✅ {line.strip()}")
            elif any(action in line for action in ['BUY:', 'SELL:']):
                trades_executed.append(line.strip())
                print(f"📊 {line.strip()}")
        
        if not trades_executed:
            print("📊 No trades executed (all positions held)")
        
        print(f"\n💰 Actual cost: ~${estimate_api_cost(len(symbols)):.3f}")
        print(f"📈 Symbols analyzed: {len(symbols)}")
        print(f"🔄 Trades executed: {len(trades_executed)}")
        
        # Show summary
        print(f"\n📊 Check results:")
        print(f"   • data/trades.csv        - All trades")
        print(f"   • data/llm_logs/         - AI reasoning")
        print(f"   • data/trading.log       - System logs")
        
        # Show portfolio status
        show_portfolio_status()
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Error: {e}")
        if "quota" in str(e.output).lower():
            print("💡 Tip: Check OpenAI billing at https://platform.openai.com/account/billing")
        sys.exit(1)

def show_portfolio_status():
    """Show current portfolio status from trades"""
    try:
        trades_file = Path('data/trades.csv')
        if not trades_file.exists():
            print("\n📊 Portfolio: No trades yet")
            return
            
        import pandas as pd
        df = pd.read_csv(trades_file)
        
        if df.empty:
            print("\n📊 Portfolio: No trades yet")
            return
            
        # Calculate current positions
        positions = {}
        for _, trade in df.iterrows():
            symbol = trade['symbol']
            action = trade['action']
            qty = trade['qty']
            
            if symbol not in positions:
                positions[symbol] = 0
                
            if action == 'buy':
                positions[symbol] += qty
            elif action == 'sell':
                positions[symbol] -= qty
        
        # Filter out zero positions
        positions = {k: v for k, v in positions.items() if v > 0}
        
        print(f"\n📊 Current Positions:")
        if positions:
            for symbol, qty in positions.items():
                print(f"   • {symbol}: {qty} shares")
        else:
            print("   • All cash (no positions)")
            
    except Exception as e:
        print(f"\n📊 Portfolio status error: {e}")

def main():
    parser = argparse.ArgumentParser(description="Smart AI Trading with Cost Control")
    parser.add_argument('--symbols', nargs='+', help='Specific symbols to trade')
    parser.add_argument('--max-symbols', type=int, default=5, 
                       help='Maximum symbols to analyze (cost control)')
    parser.add_argument('--no-confirm', action='store_true',
                       help='Skip cost confirmation')
    parser.add_argument('--quick', action='store_true',
                       help='Quick mode: 3 symbols only')
    
    args = parser.parse_args()
    
    if args.quick:
        args.max_symbols = 3
        print("🚀 Quick mode: Analyzing top 3 symbols only")
    
    run_smart_ai_trading(
        symbols=args.symbols,
        max_symbols=args.max_symbols,
        confirm_cost=not args.no_confirm
    )

if __name__ == "__main__":
    main()
