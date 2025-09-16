#!/usr/bin/env python3
"""
ChatGPT Micro-Cap Trading Dashboard
Web-based UI to monitor and analyze the $100 micro-cap experiment

Features:
- Portfolio tracking and visualization
- AI decision analysis
- Trade history and performance
- Micro-cap stock screener interface
- Real-time portfolio value
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from datetime import datetime, timedelta
import json
from pathlib import Path
import yfinance as yf
import subprocess
import sys

# Set page config
st.set_page_config(
    page_title="ChatGPT Micro-Cap Trader",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

class MicroCapDashboard:
    def __init__(self):
        self.data_dir = Path('data')
        self.trades_file = self.data_dir / 'trades.csv'
        self.equity_file = self.data_dir / 'backtest_equity.csv'
        self.llm_logs_dir = self.data_dir / 'llm_logs'
        
    def load_trades(self):
        """Load trade history"""
        if self.trades_file.exists():
            return pd.read_csv(self.trades_file)
        return pd.DataFrame()
    
    def load_ai_decisions(self):
        """Load AI decision logs"""
        decisions = []
        if self.llm_logs_dir.exists():
            for log_file in self.llm_logs_dir.glob('*.jsonl'):
                with open(log_file) as f:
                    for line in f:
                        try:
                            decisions.append(json.loads(line))
                        except:
                            continue
        return decisions
    
    def calculate_portfolio_value(self, trades_df):
        """Calculate current portfolio value"""
        if trades_df.empty:
            return 100.0, {}  # Starting cash, no positions
        
        # Calculate current positions
        positions = {}
        cash_used = 0
        
        for _, trade in trades_df.iterrows():
            symbol = trade['symbol']
            action = trade['action']
            qty = trade['qty']
            price = trade['price']
            
            if symbol not in positions:
                positions[symbol] = 0
            
            if action == 'buy':
                positions[symbol] += qty
                cash_used += qty * price + 1.0  # Include commission
            elif action == 'sell':
                positions[symbol] -= qty
                cash_used -= qty * price - 1.0  # Include commission
        
        # Remove zero positions
        positions = {k: v for k, v in positions.items() if v > 0}
        
        # Get current prices and calculate value
        total_value = 100.0 - cash_used  # Remaining cash
        position_values = {}
        
        for symbol, qty in positions.items():
            try:
                ticker = yf.Ticker(symbol)
                current_price = ticker.history(period="1d")['Close'].iloc[-1]
                position_value = qty * current_price
                position_values[symbol] = {
                    'shares': qty,
                    'current_price': current_price,
                    'value': position_value
                }
                total_value += position_value
            except:
                position_values[symbol] = {
                    'shares': qty,
                    'current_price': 0,
                    'value': 0
                }
        
        return total_value, position_values
    
    def run_screener(self):
        """Run the micro-cap screener"""
        try:
            result = subprocess.run([
                sys.executable, 'microcap_screener.py'
            ], capture_output=True, text=True, cwd='.')
            return result.stdout, result.stderr
        except Exception as e:
            return "", str(e)
    
    def run_ai_trading(self, symbols):
        """Run AI trading on selected symbols"""
        try:
            cmd = [sys.executable, 'smart_daily_trading.py', '--no-confirm', '--symbols'] + symbols
            result = subprocess.run(cmd, capture_output=True, text=True, cwd='.')
            return result.stdout, result.stderr
        except Exception as e:
            return "", str(e)

def main():
    st.title("📈 ChatGPT Micro-Cap Trading Dashboard")
    st.markdown("**The $100 to ? Experiment - AI-Powered Micro-Cap Trading**")
    
    dashboard = MicroCapDashboard()
    
    # Sidebar
    st.sidebar.title("🎯 Controls")
    
    # Load data
    trades_df = dashboard.load_trades()
    ai_decisions = dashboard.load_ai_decisions()
    
    # Calculate portfolio
    portfolio_value, positions = dashboard.calculate_portfolio_value(trades_df)
    profit_loss = portfolio_value - 100.0
    profit_pct = (profit_loss / 100.0) * 100
    
    # Main metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "Portfolio Value", 
            f"${portfolio_value:.2f}",
            f"{profit_loss:+.2f} ({profit_pct:+.1f}%)"
        )
    
    with col2:
        st.metric("Total Trades", len(trades_df))
    
    with col3:
        st.metric("AI Decisions", len(ai_decisions))
    
    with col4:
        cash_remaining = 100.0
        if not trades_df.empty:
            cash_used = (trades_df['qty'] * trades_df['price']).sum()
            cash_remaining = 100.0 - cash_used
        st.metric("Cash Remaining", f"${cash_remaining:.2f}")
    
    # Tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "📊 Portfolio", "🤖 AI Decisions", "📈 Trading", "🔍 Screener", "⚙️ Controls"
    ])
    
    with tab1:
        st.subheader("📊 Current Portfolio")
        
        if positions:
            # Portfolio composition pie chart
            position_data = []
            for symbol, data in positions.items():
                position_data.append({
                    'Symbol': symbol,
                    'Shares': data['shares'],
                    'Current Price': f"${data['current_price']:.2f}",
                    'Value': data['value'],
                    'Weight': (data['value'] / portfolio_value) * 100
                })
            
            df_positions = pd.DataFrame(position_data)
            
            col1, col2 = st.columns(2)
            
            with col1:
                fig = px.pie(
                    df_positions, 
                    values='Value', 
                    names='Symbol',
                    title="Portfolio Allocation"
                )
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                st.dataframe(df_positions, use_container_width=True)
        else:
            st.info("💰 Portfolio is 100% cash - No positions yet!")
        
        # Portfolio performance over time
        if not trades_df.empty:
            st.subheader("📈 Portfolio Performance")
            
            # Calculate daily portfolio value
            trades_df['timestamp'] = pd.to_datetime(trades_df['timestamp'])
            trades_by_date = trades_df.groupby(trades_df['timestamp'].dt.date).agg({
                'qty': 'sum',
                'price': 'mean'
            }).reset_index()
            
            # Simple performance chart (you can enhance this)
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=trades_by_date['timestamp'],
                y=[portfolio_value] * len(trades_by_date),  # Simplified
                mode='lines+markers',
                name='Portfolio Value'
            ))
            fig.add_hline(y=100, line_dash="dash", line_color="gray", 
                         annotation_text="Starting Value ($100)")
            fig.update_layout(title="Portfolio Value Over Time", yaxis_title="Value ($)")
            st.plotly_chart(fig, use_container_width=True)
    
    with tab2:
        st.subheader("🤖 AI Decision Analysis")
        
        if ai_decisions:
            # Recent AI decisions
            recent_decisions = sorted(ai_decisions, key=lambda x: x['timestamp'], reverse=True)[:10]
            
            decisions_data = []
            for decision in recent_decisions:
                result = decision.get('validation_result', {}).get('result', {})
                decisions_data.append({
                    'Time': decision['timestamp'][:19],
                    'Symbol': result.get('symbol', 'N/A'),
                    'Action': result.get('action', 'N/A').upper(),
                    'Size %': f"{result.get('size_pct', 0)*100:.1f}%",
                    'Stop Loss %': f"{result.get('stop_loss_pct', 0)*100:.1f}%",
                    'Reason': result.get('reason', 'N/A')[:50] + '...' if len(result.get('reason', '')) > 50 else result.get('reason', 'N/A')
                })
            
            st.dataframe(pd.DataFrame(decisions_data), use_container_width=True)
            
            # AI decision distribution
            actions = [d.get('validation_result', {}).get('result', {}).get('action', 'unknown') for d in ai_decisions]
            action_counts = pd.Series(actions).value_counts()
            
            fig = px.bar(
                x=action_counts.index,
                y=action_counts.values,
                title="AI Decision Distribution"
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("🤖 No AI decisions recorded yet")
    
    with tab3:
        st.subheader("📈 Trading History")
        
        if not trades_df.empty:
            # Trade history table
            display_trades = trades_df.copy()
            display_trades['timestamp'] = pd.to_datetime(display_trades['timestamp']).dt.strftime('%Y-%m-%d %H:%M')
            display_trades['price'] = display_trades['price'].round(2)
            display_trades['value'] = (display_trades['qty'] * display_trades['price']).round(2)
            
            st.dataframe(display_trades, use_container_width=True)
            
            # Trading activity chart
            trades_by_symbol = trades_df.groupby('symbol').agg({
                'qty': 'sum',
                'price': 'mean'
            }).reset_index()
            
            fig = px.bar(
                trades_by_symbol,
                x='symbol',
                y='qty',
                title="Shares Traded by Symbol"
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("📈 No trades executed yet")
    
    with tab4:
        st.subheader("🔍 Micro-Cap Stock Screener")
        
        if st.button("🔍 Run Micro-Cap Screener"):
            with st.spinner("Screening micro-cap stocks..."):
                stdout, stderr = dashboard.run_screener()
                
                if stdout:
                    st.text(stdout)
                if stderr:
                    st.error(stderr)
                
                # Load the generated watchlist
                watchlist_file = Path('microcap_watchlist.csv')
                if watchlist_file.exists():
                    watchlist_df = pd.read_csv(watchlist_file)
                    st.subheader("📊 Screened Micro-Cap Stocks")
                    st.dataframe(watchlist_df, use_container_width=True)
    
    with tab5:
        st.subheader("⚙️ Trading Controls")
        
        # Manual trading trigger
        st.markdown("### 🤖 Run AI Trading")
        
        # Symbol selection
        default_symbols = ['FCEL', 'STEM', 'HYLN', 'SPCE', 'SAVA']
        selected_symbols = st.multiselect(
            "Select symbols for AI analysis:",
            options=default_symbols,
            default=default_symbols[:3]
        )
        
        if st.button("🚀 Run AI Trading"):
            if selected_symbols:
                with st.spinner(f"Running AI analysis on {len(selected_symbols)} symbols..."):
                    stdout, stderr = dashboard.run_ai_trading(selected_symbols)
                    
                    if stdout:
                        st.text(stdout)
                    if stderr:
                        st.error(stderr)
                    
                    # Refresh the page data
                    st.experimental_rerun()
            else:
                st.warning("Please select at least one symbol")
        
        # Configuration display
        st.markdown("### 📋 Current Configuration")
        try:
            with open('config.yaml') as f:
                config_content = f.read()
                st.code(config_content, language='yaml')
        except:
            st.error("Could not load config.yaml")

if __name__ == "__main__":
    main()
