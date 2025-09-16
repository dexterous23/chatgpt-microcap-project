#!/usr/bin/env python3
"""
Manual Trading Dashboard - Clean Slate Approach
User gets AI recommendations, manually enters actual trades, tracks real $100 experiment
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import json
import yfinance as yf
import yaml
import subprocess
import sys
from pathlib import Path
import os

# Page config
st.set_page_config(
    page_title="$100 Micro-Cap Experiment", 
    page_icon="💰",
    layout="wide"
)

class ManualTradingSystem:
    def __init__(self):
        self.trades_file = Path('data/manual_trades.csv')
        self.portfolio_file = Path('data/portfolio_state.json')
        self.recommendations_file = Path('data/ai_recommendations.json')
        self.data_dir = Path('data')
        self.data_dir.mkdir(exist_ok=True)
        
    def load_portfolio_state(self):
        """Load current portfolio state"""
        if self.portfolio_file.exists():
            with open(self.portfolio_file) as f:
                return json.load(f)
        return {
            'starting_capital': 100.0,
            'current_cash': 100.0,
            'positions': {},  # {symbol: {'shares': X, 'avg_cost': Y}}
            'total_invested': 0.0,
            'realized_pnl': 0.0
        }
    
    def save_portfolio_state(self, portfolio):
        """Save portfolio state"""
        with open(self.portfolio_file, 'w') as f:
            json.dump(portfolio, f, indent=2)
    
    def load_trades(self):
        """Load manual trade history"""
        if self.trades_file.exists():
            return pd.read_csv(self.trades_file)
        return pd.DataFrame(columns=['date', 'symbol', 'action', 'shares', 'price', 'total_cost', 'notes'])
    
    def save_trade(self, trade_data):
        """Save a new trade"""
        trades_df = self.load_trades()
        new_trade = pd.DataFrame([trade_data])
        if trades_df.empty:
            trades_df = new_trade
        else:
            trades_df = pd.concat([trades_df, new_trade], ignore_index=True)
        trades_df.to_csv(self.trades_file, index=False)
    
    def get_ai_recommendations(self, symbols):
        """Get AI recommendations for given symbols"""
        try:
            # Load config
            with open('config.yaml') as f:
                config = yaml.safe_load(f)
            
            from decision_engine import setup_openai_client, decide
            import utils
            
            # Setup OpenAI client
            client = setup_openai_client(config)
            if not client:
                return None, "OpenAI client not available"
            
            recommendations = []
            portfolio = self.load_portfolio_state()
            
            for symbol in symbols:
                try:
                    # Get current market data
                    ticker = yf.Ticker(symbol)
                    hist = ticker.history(period="5d")
                    if hist.empty:
                        continue
                        
                    symbol_data = {
                        'symbol': symbol,
                        'current_price': float(hist['Close'].iloc[-1]),
                        'volume': int(hist['Volume'].iloc[-1]),
                        'price_change_pct': ((hist['Close'].iloc[-1] - hist['Close'].iloc[0]) / hist['Close'].iloc[0]) * 100,
                        'high_52w': float(hist['High'].max()),
                        'low_52w': float(hist['Low'].min())
                    }
                    
                    # Get AI decision (but don't execute)
                    decision = decide(symbol, symbol_data, config, client)
                    decision['current_price'] = symbol_data['current_price']
                    decision['market_data'] = symbol_data
                    recommendations.append(decision)
                    
                except Exception as e:
                    st.error(f"Error getting recommendation for {symbol}: {e}")
                    
            return recommendations, None
            
        except Exception as e:
            return None, str(e)
    
    def calculate_portfolio_value(self, portfolio):
        """Calculate current portfolio value with live prices"""
        total_value = portfolio['current_cash']
        position_values = {}
        
        for symbol, position in portfolio['positions'].items():
            try:
                ticker = yf.Ticker(symbol)
                current_price = ticker.history(period="1d")['Close'].iloc[-1]
                position_value = position['shares'] * current_price
                position_values[symbol] = {
                    'shares': position['shares'],
                    'avg_cost': position['avg_cost'],
                    'current_price': current_price,
                    'position_value': position_value,
                    'unrealized_pnl': position_value - (position['shares'] * position['avg_cost'])
                }
                total_value += position_value
            except:
                position_values[symbol] = {
                    'shares': position['shares'],
                    'avg_cost': position['avg_cost'],
                    'current_price': position['avg_cost'],
                    'position_value': position['shares'] * position['avg_cost'],
                    'unrealized_pnl': 0
                }
                total_value += position['shares'] * position['avg_cost']
        
        return total_value, position_values

def main():
    st.title("💰 The $100 Micro-Cap Experiment")
    st.markdown("**Manual Trading Dashboard - AI Recommendations + Real Trades**")
    
    system = ManualTradingSystem()
    portfolio = system.load_portfolio_state()
    trades_df = system.load_trades()
    
    # Calculate current values
    total_value, position_values = system.calculate_portfolio_value(portfolio)
    total_pnl = total_value - portfolio['starting_capital']
    total_pnl_pct = (total_pnl / portfolio['starting_capital']) * 100
    
    # Main metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "Total Portfolio Value", 
            f"${total_value:.2f}",
            f"{total_pnl:+.2f} ({total_pnl_pct:+.1f}%)"
        )
    
    with col2:
        st.metric("Available Cash", f"${portfolio['current_cash']:.2f}")
    
    with col3:
        st.metric("Total Trades", len(trades_df))
    
    with col4:
        st.metric("Active Positions", len(portfolio['positions']))
    
    # Tabs
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "🤖 AI Recommendations", "📝 Manual Trade Entry", "📊 Portfolio", "📈 Trade History", "⚙️ Settings"
    ])
    
    with tab1:
        st.subheader("🤖 Get AI Stock Recommendations")
        st.markdown("*Get GPT-4 powered analysis and recommendations - you decide whether to trade*")
        
        # Symbol input
        col1, col2 = st.columns([3, 1])
        with col1:
            symbols_input = st.text_input(
                "Enter stock symbols (comma-separated):", 
                value="FCEL,STEM,HYLN,SPCE,SAVA",
                help="Enter micro-cap stock symbols you want AI analysis for"
            )
        
        with col2:
            get_recommendations = st.button("🧠 Get AI Recommendations", type="primary")
        
        if get_recommendations and symbols_input:
            symbols = [s.strip().upper() for s in symbols_input.split(',')]
            
            with st.spinner(f"Getting GPT-4 analysis for {len(symbols)} stocks..."):
                recommendations, error = system.get_ai_recommendations(symbols)
                
                if error:
                    st.error(f"Error: {error}")
                elif recommendations:
                    st.success(f"✅ Got {len(recommendations)} AI recommendations!")
                    
                    for rec in recommendations:
                        action_color = "🟢" if rec['action'] == 'buy' else "🔴" if rec['action'] == 'sell' else "🟡"
                        confidence_emoji = "🎯" if rec.get('confidence') == 'high' else "📊" if rec.get('confidence') == 'medium' else "🤔"
                        
                        with st.expander(f"{action_color} {rec['symbol']} - {rec['action'].upper()} {confidence_emoji} ({rec.get('confidence', 'unknown')} confidence)"):
                            
                            # Key metrics row
                            col1, col2, col3, col4 = st.columns(4)
                            with col1:
                                st.metric("Current Price", f"${rec['current_price']:.2f}")
                            with col2:
                                st.metric("Action", rec['action'].upper())
                            with col3:
                                st.metric("Position Size", f"{rec['size_pct']*100:.1f}%")
                            with col4:
                                st.metric("Stop Loss", f"{rec['stop_loss_pct']*100:.1f}%")
                            
                            # Investment calculation
                            recommended_investment = portfolio['current_cash'] * rec['size_pct']
                            shares_to_buy = int(recommended_investment / rec['current_price']) if rec['current_price'] > 0 else 0
                            
                            col1, col2 = st.columns(2)
                            with col1:
                                st.metric("💰 Investment Amount", f"${recommended_investment:.2f}")
                            with col2:
                                st.metric("📈 Shares to Buy", f"{shares_to_buy}")
                            
                            # AI REASONING PROCESS
                            st.markdown("---")
                            st.markdown("### 🧠 **Complete AI Analysis Process**")
                            
                            # Market Analysis
                            if rec.get('market_analysis'):
                                st.markdown("#### 📈 **Market Data Analysis**")
                                st.info(rec['market_analysis'])
                            
                            # Fundamental View
                            if rec.get('fundamental_view'):
                                st.markdown("#### 🏢 **Fundamental Assessment**")
                                st.info(rec['fundamental_view'])
                            
                            # Risk/Reward
                            if rec.get('risk_reward'):
                                st.markdown("#### ⚖️ **Risk/Reward Evaluation**")
                                st.warning(rec['risk_reward'])
                            
                            # Position Logic
                            if rec.get('position_logic'):
                                st.markdown("#### 🎯 **Position Sizing Logic**")
                                st.info(rec['position_logic'])
                            
                            # Risk Management
                            if rec.get('risk_management'):
                                st.markdown("#### 🛡️ **Risk Management Plan**")
                                st.error(rec['risk_management'])
                            
                            # Key insights
                            col1, col2 = st.columns(2)
                            with col1:
                                if rec.get('upside_target'):
                                    st.success(f"🎯 **Upside Target:** {rec['upside_target']}")
                            with col2:
                                if rec.get('key_risks'):
                                    st.error(f"⚠️ **Key Risks:** {rec['key_risks']}")
                            
                            # Final summary
                            st.markdown("#### 📋 **Executive Summary**")
                            st.markdown(f"**Final Decision:** {rec['reason']}")
                            
                            # Action button
                            if rec['action'] == 'buy' and portfolio['current_cash'] >= recommended_investment:
                                st.markdown("---")
                                if st.button(f"📝 Use This Analysis for {rec['symbol']} Trade Entry", key=f"use_{rec['symbol']}", type="primary"):
                                    st.session_state[f'trade_symbol'] = rec['symbol']
                                    st.session_state[f'trade_price'] = rec['current_price']
                                    st.session_state[f'trade_shares'] = shares_to_buy
                                    detailed_notes = f"AI Analysis Summary:\n• {rec.get('market_analysis', 'N/A')[:100]}...\n• Target: {rec.get('upside_target', 'N/A')}\n• Risks: {rec.get('key_risks', 'N/A')[:100]}..."
                                    st.session_state[f'trade_notes'] = detailed_notes
                                    st.success(f"✅ Complete AI analysis transferred to trade entry for {rec['symbol']}!")
                                    st.rerun()
                            elif rec['action'] == 'buy':
                                st.warning(f"💰 Insufficient funds: Need ${recommended_investment:.2f}, have ${portfolio['current_cash']:.2f}")
                            elif rec['action'] == 'hold':
                                st.info("💡 AI recommends holding current position or waiting for better entry")
                            elif rec['action'] == 'sell':
                                st.warning("🔴 AI recommends selling if you own this position")
    
    with tab2:
        st.subheader("📝 Manual Trade Entry")
        st.markdown("*Enter your actual trades here - this tracks your real $100 experiment*")
        
        col1, col2 = st.columns(2)
        
        with col1:
            trade_symbol = st.text_input(
                "Stock Symbol:", 
                value=st.session_state.get('trade_symbol', ''),
                key='manual_symbol'
            )
            trade_action = st.selectbox("Action:", ['buy', 'sell'])
            trade_shares = st.number_input(
                "Number of Shares:", 
                min_value=1, 
                value=st.session_state.get('trade_shares', 1),
                key='manual_shares'
            )
        
        with col2:
            trade_price = st.number_input(
                "Price per Share:", 
                min_value=0.01, 
                value=st.session_state.get('trade_price', 1.0),
                step=0.01,
                key='manual_price'
            )
            trade_date = st.date_input("Trade Date:", value=datetime.now().date())
            trade_notes = st.text_area(
                "Notes/Reason:", 
                value=st.session_state.get('trade_notes', ''),
                key='manual_notes'
            )
        
        # Calculate trade details
        total_cost = trade_shares * trade_price
        
        if trade_action == 'buy':
            st.info(f"💰 Total Cost: ${total_cost:.2f} | Available Cash: ${portfolio['current_cash']:.2f}")
            can_afford = total_cost <= portfolio['current_cash']
        else:
            current_position = portfolio['positions'].get(trade_symbol, {}).get('shares', 0)
            st.info(f"📊 Selling {trade_shares} shares | Current Position: {current_position} shares")
            can_afford = trade_shares <= current_position
        
        # Execute trade button
        if st.button("💸 Execute Trade", type="primary", disabled=not can_afford):
            if trade_symbol and trade_shares > 0 and trade_price > 0:
                # Update portfolio
                if trade_action == 'buy':
                    portfolio['current_cash'] -= total_cost
                    if trade_symbol not in portfolio['positions']:
                        portfolio['positions'][trade_symbol] = {'shares': 0, 'avg_cost': 0}
                    
                    # Update average cost
                    current_shares = portfolio['positions'][trade_symbol]['shares']
                    current_avg = portfolio['positions'][trade_symbol]['avg_cost']
                    new_total_shares = current_shares + trade_shares
                    new_avg_cost = ((current_shares * current_avg) + (trade_shares * trade_price)) / new_total_shares
                    
                    portfolio['positions'][trade_symbol]['shares'] = new_total_shares
                    portfolio['positions'][trade_symbol]['avg_cost'] = new_avg_cost
                    
                elif trade_action == 'sell':
                    portfolio['current_cash'] += total_cost
                    portfolio['positions'][trade_symbol]['shares'] -= trade_shares
                    
                    # Remove position if shares = 0
                    if portfolio['positions'][trade_symbol]['shares'] <= 0:
                        del portfolio['positions'][trade_symbol]
                
                # Save trade
                trade_data = {
                    'date': trade_date.strftime('%Y-%m-%d'),
                    'symbol': trade_symbol,
                    'action': trade_action,
                    'shares': trade_shares,
                    'price': trade_price,
                    'total_cost': total_cost,
                    'notes': trade_notes
                }
                
                system.save_trade(trade_data)
                system.save_portfolio_state(portfolio)
                
                st.success(f"✅ Trade executed: {trade_action.upper()} {trade_shares} {trade_symbol} @ ${trade_price:.2f}")
                
                # Clear form
                for key in ['trade_symbol', 'trade_price', 'trade_shares', 'trade_notes']:
                    if key in st.session_state:
                        del st.session_state[key]
                
                st.rerun()
        
        if not can_afford:
            if trade_action == 'buy':
                st.error(f"❌ Insufficient funds! Need ${total_cost:.2f}, have ${portfolio['current_cash']:.2f}")
            else:
                st.error(f"❌ Insufficient shares! Trying to sell {trade_shares}, have {current_position}")
    
    with tab3:
        st.subheader("📊 Current Portfolio")
        
        if portfolio['positions']:
            # Portfolio allocation chart
            allocation_data = []
            total_position_value = 0
            
            for symbol, data in position_values.items():
                allocation_data.append({
                    'Symbol': symbol,
                    'Shares': data['shares'],
                    'Avg Cost': f"${data['avg_cost']:.2f}",
                    'Current Price': f"${data['current_price']:.2f}",
                    'Position Value': data['position_value'],
                    'Unrealized P&L': data['unrealized_pnl'],
                    'P&L %': f"{(data['unrealized_pnl']/(data['shares']*data['avg_cost']))*100:+.1f}%"
                })
                total_position_value += data['position_value']
            
            # Add cash as "position"
            allocation_data.append({
                'Symbol': 'CASH',
                'Shares': '-',
                'Avg Cost': '-',
                'Current Price': '-',
                'Position Value': portfolio['current_cash'],
                'Unrealized P&L': 0,
                'P&L %': '0.0%'
            })
            
            df_positions = pd.DataFrame(allocation_data)
            
            col1, col2 = st.columns(2)
            
            with col1:
                # Pie chart
                fig = px.pie(
                    df_positions, 
                    values='Position Value', 
                    names='Symbol',
                    title="Portfolio Allocation"
                )
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                st.dataframe(df_positions, use_container_width=True)
        else:
            st.info("💰 Portfolio is 100% cash - No positions yet!")
            st.metric("Available for Trading", f"${portfolio['current_cash']:.2f}")
    
    with tab4:
        st.subheader("📈 Trade History")
        
        if not trades_df.empty:
            # Display trades
            display_trades = trades_df.copy()
            display_trades['total_cost'] = display_trades['total_cost'].round(2)
            display_trades['price'] = display_trades['price'].round(2)
            
            st.dataframe(display_trades, use_container_width=True)
            
            # Trading activity
            if len(trades_df) > 1:
                fig = px.bar(
                    trades_df.groupby('symbol').size().reset_index(name='count'),
                    x='symbol', y='count',
                    title="Trades by Symbol"
                )
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("📈 No trades recorded yet")
    
    with tab5:
        st.subheader("⚙️ Settings & Configuration")
        
        # Reset portfolio option
        st.markdown("### 🔄 Reset Experiment")
        if st.button("🚨 Reset to $100 (DANGER)", type="secondary"):
            if st.checkbox("I understand this will delete all data"):
                portfolio = {
                    'starting_capital': 100.0,
                    'current_cash': 100.0,
                    'positions': {},
                    'total_invested': 0.0,
                    'realized_pnl': 0.0
                }
                system.save_portfolio_state(portfolio)
                if system.trades_file.exists():
                    system.trades_file.unlink()
                st.success("✅ Portfolio reset to $100!")
                st.rerun()
        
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
