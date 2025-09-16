#!/usr/bin/env python3
"""
Micro-Cap Stock Screener
Finds and analyzes true micro-cap stocks (market cap < $300M) for AI trading

Features:
- Market cap filtering
- Volume and liquidity checks  
- Price range filtering
- Sector diversification
- AI-friendly data formatting
"""

import yfinance as yf
import pandas as pd
import requests
import time
from typing import List, Dict, Any
import json
from datetime import datetime, timedelta

class MicroCapScreener:
    def __init__(self):
        self.min_market_cap = 50_000_000   # $50M minimum
        self.max_market_cap = 300_000_000  # $300M maximum (true micro-cap)
        self.min_price = 1.0               # Avoid penny stocks
        self.max_price = 50.0              # Keep affordable for $100 budget
        self.min_volume = 50_000           # Minimum daily volume
        
    def get_microcap_candidates(self) -> List[str]:
        """Get list of potential micro-cap stocks to analyze"""
        
        # Known micro-cap stocks (you can expand this list)
        microcap_candidates = [
            # Technology micro-caps
            'BOLT', 'CLOV', 'WISH', 'GOEV', 'RIDE', 'WKHS', 'HYLN',
            # Healthcare/Biotech micro-caps  
            'SAVA', 'PROG', 'ATOS', 'OCGN', 'VXRT', 'NVAX', 'CRSP',
            # Energy/Materials micro-caps
            'GEVO', 'PLUG', 'FCEL', 'BE', 'BLDP', 'CLNE', 'KTOS',
            # Consumer micro-caps
            'BBBY', 'EXPR', 'GME', 'AMC', 'CLOV', 'ROOT', 'SOFI',
            # Industrial micro-caps
            'SPCE', 'ASTR', 'RKLB', 'PL', 'DMTK', 'STEM', 'QS'
        ]
        
        return microcap_candidates
    
    def screen_stock(self, symbol: str) -> Dict[str, Any]:
        """Screen individual stock for micro-cap criteria"""
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info
            hist = ticker.history(period="5d")
            
            if hist.empty:
                return None
                
            current_price = float(hist['Close'].iloc[-1])
            avg_volume = int(hist['Volume'].mean())
            
            # Get market cap
            market_cap = info.get('marketCap', 0)
            if market_cap == 0:
                shares_outstanding = info.get('sharesOutstanding', 0)
                if shares_outstanding > 0:
                    market_cap = shares_outstanding * current_price
            
            # Calculate metrics
            price_change_5d = ((current_price - float(hist['Close'].iloc[0])) / float(hist['Close'].iloc[0])) * 100
            
            # Check criteria
            meets_criteria = (
                self.min_market_cap <= market_cap <= self.max_market_cap and
                self.min_price <= current_price <= self.max_price and
                avg_volume >= self.min_volume
            )
            
            return {
                'symbol': symbol,
                'current_price': current_price,
                'market_cap': market_cap,
                'avg_volume': avg_volume,
                'price_change_5d': price_change_5d,
                'sector': info.get('sector', 'Unknown'),
                'industry': info.get('industry', 'Unknown'),
                'meets_criteria': meets_criteria,
                'volatility_score': abs(price_change_5d),  # Simple volatility measure
                'affordable_shares': int(25 / current_price) if current_price > 0 else 0  # For $25 position
            }
            
        except Exception as e:
            print(f"Error screening {symbol}: {e}")
            return None
    
    def find_microcaps(self, max_stocks: int = 10) -> List[Dict[str, Any]]:
        """Find and rank micro-cap stocks suitable for $100 portfolio"""
        
        print("🔍 Screening micro-cap stocks...")
        candidates = self.get_microcap_candidates()
        screened_stocks = []
        
        for symbol in candidates:
            print(f"   Analyzing {symbol}...")
            result = self.screen_stock(symbol)
            if result and result['meets_criteria']:
                screened_stocks.append(result)
            time.sleep(0.1)  # Be nice to the API
        
        # Sort by volatility (higher volatility = more potential for growth)
        screened_stocks.sort(key=lambda x: x['volatility_score'], reverse=True)
        
        # Filter for diversity (max 2 per sector)
        diverse_stocks = []
        sector_count = {}
        
        for stock in screened_stocks:
            sector = stock['sector']
            if sector_count.get(sector, 0) < 2:
                diverse_stocks.append(stock)
                sector_count[sector] = sector_count.get(sector, 0) + 1
                
            if len(diverse_stocks) >= max_stocks:
                break
        
        return diverse_stocks[:max_stocks]
    
    def create_microcap_watchlist(self, filename: str = 'microcap_watchlist.csv'):
        """Create a watchlist of screened micro-cap stocks"""
        
        microcaps = self.find_microcaps()
        
        if not microcaps:
            print("❌ No suitable micro-cap stocks found!")
            return None
            
        # Create DataFrame
        df = pd.DataFrame(microcaps)
        
        # Format for readability
        df['market_cap_m'] = (df['market_cap'] / 1_000_000).round(1)
        df['price'] = df['current_price'].round(2)
        df['volume_k'] = (df['avg_volume'] / 1000).round(0)
        
        # Select columns for watchlist
        watchlist_df = df[['symbol', 'price', 'market_cap_m', 'volume_k', 
                          'price_change_5d', 'sector', 'affordable_shares']].copy()
        
        watchlist_df.columns = ['Symbol', 'Price', 'MarketCap_M', 'Volume_K', 
                               'Change_5D_%', 'Sector', 'Shares_for_$25']
        
        # Save to CSV
        watchlist_df.to_csv(filename, index=False)
        
        print(f"\n📊 Found {len(microcaps)} suitable micro-cap stocks:")
        print(f"📁 Saved to: {filename}")
        print("\n" + "="*80)
        print(watchlist_df.to_string(index=False))
        print("="*80)
        
        return filename

def main():
    """Run micro-cap screening"""
    screener = MicroCapScreener()
    
    print("🎯 ChatGPT Micro-Cap Stock Screener")
    print("💰 Finding stocks suitable for $100 portfolio")
    print(f"📈 Criteria: ${screener.min_market_cap/1e6:.0f}M - ${screener.max_market_cap/1e6:.0f}M market cap")
    print(f"💵 Price range: ${screener.min_price} - ${screener.max_price}")
    print(f"📊 Min volume: {screener.min_volume:,} shares/day")
    print()
    
    watchlist_file = screener.create_microcap_watchlist()
    
    if watchlist_file:
        print(f"\n🚀 Ready for AI trading:")
        print(f"   python smart_daily_trading.py --symbols-file {watchlist_file}")
        print(f"   python main.py --mode paper --symbols-file {watchlist_file}")

if __name__ == "__main__":
    main()
