#!/usr/bin/env python3
"""
AI Portfolio Manager - Complete Trading Decision System
AI analyzes portfolio and makes specific trade recommendations with exact quantities and timing
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import json
import yfinance as yf
import yaml
from pathlib import Path
import os
from decision_engine import setup_openai_client, decide
import logging

# Configure page
st.set_page_config(
    page_title="AI Portfolio Manager", 
    page_icon="🤖",
    layout="wide"
)

class AIPortfolioManager:
    def __init__(self):
        self.data_dir = Path('data')
        self.data_dir.mkdir(exist_ok=True)
        self.portfolio_file = self.data_dir / 'portfolio_state.json'
        self.trades_file = self.data_dir / 'manual_trades.csv'
        self.decisions_file = self.data_dir / 'ai_decisions.json'
        
        # Micro-cap universe (AI will choose from these)
        self.universe = [
            'FCEL', 'STEM', 'HYLN', 'SPCE', 'SAVA', 'GEVO', 'PLUG', 
            'CLNE', 'BE', 'BLDP', 'KTOS', 'QS', 'NVAX', 'OCGN', 'VXRT'
        ]
        
    def load_portfolio(self):
        """Load current portfolio state"""
        if self.portfolio_file.exists():
            with open(self.portfolio_file) as f:
                return json.load(f)
        return {
            'cash': 100.0,
            'positions': {},  # {symbol: {'shares': X, 'avg_cost': Y}}
            'last_decision_date': None
        }
    
    def save_portfolio(self, portfolio):
        """Save portfolio state"""
        with open(self.portfolio_file, 'w') as f:
            json.dump(portfolio, f, indent=2)
    
    def load_trades(self):
        """Load trade history"""
        if self.trades_file.exists():
            return pd.read_csv(self.trades_file)
        return pd.DataFrame(columns=['date', 'symbol', 'action', 'shares', 'price', 'total_cost', 'ai_reasoning'])
    
    def save_trade(self, trade_data):
        """Save a new trade"""
        trades_df = self.load_trades()
        new_trade = pd.DataFrame([trade_data])
        trades_df = pd.concat([trades_df, new_trade], ignore_index=True) if not trades_df.empty else new_trade
        trades_df.to_csv(self.trades_file, index=False)
    
    def get_current_prices(self, symbols):
        """Get current prices for symbols"""
        prices = {}
        for symbol in symbols:
            try:
                ticker = yf.Ticker(symbol)
                hist = ticker.history(period="1d")
                if not hist.empty:
                    prices[symbol] = float(hist['Close'].iloc[-1])
            except:
                continue
        return prices
    
    def calculate_portfolio_value(self, portfolio):
        """Calculate total portfolio value"""
        total_value = portfolio['cash']
        position_values = {}
        
        if portfolio['positions']:
            symbols = list(portfolio['positions'].keys())
            current_prices = self.get_current_prices(symbols)
            
            for symbol, position in portfolio['positions'].items():
                current_price = current_prices.get(symbol, position['avg_cost'])
                position_value = position['shares'] * current_price
                position_values[symbol] = {
                    'shares': position['shares'],
                    'avg_cost': position['avg_cost'],
                    'current_price': current_price,
                    'position_value': position_value,
                    'unrealized_pnl': position_value - (position['shares'] * position['avg_cost'])
                }
                total_value += position_value
        
        return total_value, position_values
    
    def get_ai_portfolio_decision(self, portfolio):
        """Get AI's complete portfolio decision"""
        try:
            with open('config.yaml') as f:
                config = yaml.safe_load(f)
            
            client = setup_openai_client(config)
            if not client:
                return None, "AI not available"
            
            # Get current market data for universe
            current_prices = self.get_current_prices(self.universe)
            
            # Calculate current portfolio value
            total_value, position_values = self.calculate_portfolio_value(portfolio)
            
            # Load the enhanced prompt template
            with open('prompts/prompt_template.txt') as f:
                prompt_template = f.read()
            
            # Create comprehensive portfolio analysis prompt
            portfolio_prompt = prompt_template + f"""

CURRENT PORTFOLIO STATE:
- Total Value: ${total_value:.2f}
- Available Cash: ${portfolio['cash']:.2f}
- Starting Capital: $100.00
- Current P&L: ${total_value - 100:.2f} ({((total_value/100 - 1)*100):+.1f}%)

CURRENT POSITIONS:
"""
            
            if portfolio['positions']:
                for symbol, pos in position_values.items():
                    portfolio_prompt += f"- {symbol}: {pos['shares']} shares @ ${pos['avg_cost']:.2f} avg (Current: ${pos['current_price']:.2f}, P&L: ${pos['unrealized_pnl']:+.2f})\n"
            else:
                portfolio_prompt += "- No current positions (100% cash)\n"
            
            portfolio_prompt += f"""
AVAILABLE STOCKS (Current Prices):
"""
            for symbol, price in current_prices.items():
                portfolio_prompt += f"- {symbol}: ${price:.2f}\n"
            
            portfolio_prompt += f"""
AGGRESSIVE 6-MONTH MICRO-CAP EXPERIMENT:
You're managing a $100 account for aggressive weekly trading using INDmoney with fractional shares. Goal: Maximize returns through high-frequency momentum trading.

WEEKLY TRADING MISSION:
- Find micro-caps with 5-20% weekly momentum 
- Use fractional shares to deploy 95-100% of capital
- Target 15-30% gains within 1-2 weeks per trade
- Weekly position reviews - cut losers, ride winners
- Compound aggressively over 6 months

FRACTIONAL SHARE STRATEGY:
- Deploy ALL available cash using fractional shares
- Example: $23.47 available = buy 3.78 shares of $6.20 stock
- No cash sitting idle - always fully invested
- Precise dollar amounts, not round share counts

THIS WEEK'S FOCUS:
1. Scan for micro-caps with unusual volume/momentum THIS WEEK
2. Look for breakouts, earnings catalysts, news-driven moves
3. Quick entry/exit strategy - tight stops, fast profits
4. Review ALL current positions for profit-taking or stop-outs

EXAMPLE AGGRESSIVE TRADES:
- BUY $32.45 worth FCEL (5.23 fractional shares) - immediate breakout play
- SELL 100% STEM position - take 18% profit after 1 week
- ADD $27.33 to HYLN position - momentum continuation
- Total: 98.5% cash deployed, 1.5% for next opportunity

Return your aggressive weekly trading plan using the updated JSON format from the prompt template."""
            
            # Get AI decision
            try:
                # Prepare API call parameters based on model
                model_name = config['openai']['model']
                api_params = {
                    'model': model_name,
                    'messages': [
                        {"role": "system", "content": "You are an expert aggressive micro-cap day trader. You must return ONLY valid JSON in the exact format specified - no explanations, no markdown, just pure JSON."},
                        {"role": "user", "content": portfolio_prompt}
                    ]
                }
                
                # GPT-5 uses default parameters, GPT-4 models can use custom parameters
                if model_name.startswith('gpt-5'):
                    # GPT-5 - use defaults only
                    pass
                else:
                    # GPT-4 models - use custom parameters
                    if config['openai']['max_tokens']:
                        api_params['max_tokens'] = config['openai']['max_tokens']
                    if config['openai']['temperature'] is not None:
                        api_params['temperature'] = config['openai']['temperature']
                
                response = client.chat.completions.create(**api_params)
                
                response_text = response.choices[0].message.content.strip()
                
                # Clean response text for JSON parsing
                if response_text.startswith('```json'):
                    response_text = response_text[7:]
                if response_text.endswith('```'):
                    response_text = response_text[:-3]
                response_text = response_text.strip()
                
                # Parse JSON response
                if not response_text:
                    return None, "AI returned empty response"
                    
                decision_data = json.loads(response_text)
                
                # Log the decision
                timestamp = datetime.now().isoformat()
                log_entry = {
                    'timestamp': timestamp,
                    'portfolio_value': total_value,
                    'available_cash': portfolio['cash'],
                    'decision': decision_data
                }
                
                # Save decision log
                decisions = []
                if self.decisions_file.exists():
                    with open(self.decisions_file) as f:
                        decisions = json.load(f)
                decisions.append(log_entry)
                
                with open(self.decisions_file, 'w') as f:
                    json.dump(decisions, f, indent=2)
                
                return decision_data, None
                
            except json.JSONDecodeError as e:
                return None, f"AI returned invalid JSON: {e}"
            except Exception as e:
                return None, f"AI error: {e}"
                
        except Exception as e:
            return None, f"System error: {e}"

def main():
    st.title("🤖 AI Portfolio Manager")
    st.markdown("**Your AI makes all trading decisions - you just execute them**")
    
    manager = AIPortfolioManager()
    portfolio = manager.load_portfolio()
    trades_df = manager.load_trades()
    
    # Calculate current values
    total_value, position_values = manager.calculate_portfolio_value(portfolio)
    total_pnl = total_value - 100.0
    total_pnl_pct = (total_pnl / 100.0) * 100
    
    # Main metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "Portfolio Value", 
            f"${total_value:.2f}",
            f"{total_pnl:+.2f} ({total_pnl_pct:+.1f}%)"
        )
    
    with col2:
        st.metric("Available Cash", f"${portfolio['cash']:.2f}")
    
    with col3:
        st.metric("Total Trades", len(trades_df))
    
    with col4:
        st.metric("Active Positions", len(portfolio['positions']))
    
    # Main sections
    tab1, tab2, tab3, tab4 = st.tabs([
        "🎯 AI Decision", "📝 Execute Trade", "📊 Portfolio", "📈 History"
    ])
    
    with tab1:
        st.subheader("🎯 Get AI Trading Decision")
        st.markdown("*AI analyzes your portfolio and tells you exactly what to trade today*")
        
        if st.button("🧠 Get AI Portfolio Decision", type="primary", use_container_width=True):
            with st.spinner("AI analyzing your portfolio and market opportunities..."):
                decision, error = manager.get_ai_portfolio_decision(portfolio)
                
                if error:
                    st.error(f"❌ {error}")
                elif decision:
                    st.success("✅ AI has analyzed your portfolio and made a decision!")
                    
                    # Header with weekly strategy
                    strategy_map = {
                        "aggressive_momentum": "🚀 Aggressive Momentum Trading",
                        "quick_scalping": "⚡ Quick Scalping Strategy", 
                        "swing_trading": "📈 Swing Trading Mode",
                        "rebalancing": "⚖️ Portfolio Rebalancing"
                    }
                    
                    weekly_strategy = decision.get('weekly_strategy', 'aggressive_momentum')
                    st.success(f"**🤖 AI WEEKLY STRATEGY: {strategy_map.get(weekly_strategy, 'Unknown')}**")
                    
                    # Momentum Analysis
                    with st.expander("🚀 **This Week's Momentum Analysis**", expanded=True):
                        st.info(decision.get('momentum_analysis', 'N/A'))
                    
                    # Position Review  
                    with st.expander("📊 **Current Position Review**"):
                        st.info(decision.get('position_review', 'N/A'))
                    
                    # Individual Trades
                    trades = decision.get('trades', [])
                    if trades:
                        st.markdown("### 💼 **Recommended Trades**")
                        
                        total_investment = 0
                        for i, trade in enumerate(trades):
                            action = trade.get('action', 'hold')
                            symbol = trade.get('symbol', 'N/A')
                            conviction = trade.get('conviction', 'medium')
                            
                            # Color coding and emojis
                            if action == 'buy':
                                action_color = "🟢"
                            elif action == 'sell':
                                action_color = "🔴" 
                            else:
                                action_color = "🟡"
                                
                            conviction_emoji = "🎯" if conviction == 'high' else "📊" if conviction == 'medium' else "🤔"
                            
                            with st.expander(f"{action_color} **Trade #{i+1}: {action.upper()} {symbol}** {conviction_emoji} ({conviction} conviction)", expanded=True):
                                
                                if action in ['buy', 'sell', 'add', 'trim']:
                                    # Trade metrics with fractional shares
                                    col1, col2, col3, col4 = st.columns(4)
                                    
                                    with col1:
                                        fractional_shares = trade.get('fractional_shares', 0)
                                        st.metric("📊 Fractional Shares", f"{fractional_shares:.2f}")
                                    with col2:
                                        # Display buy price range
                                        buy_range = trade.get('buy_price_range', {})
                                        if buy_range and 'min' in buy_range and 'max' in buy_range:
                                            min_price = buy_range['min']
                                            max_price = buy_range['max']
                                            st.metric("💵 Buy Range", f"${min_price:.2f} - ${max_price:.2f}")
                                        else:
                                            st.metric("💰 Target Price", f"${trade.get('target_price', 0):.2f}")
                                    with col3:
                                        st.metric("🛡️ Stop Loss", f"${trade.get('stop_loss_price', 0):.2f}")
                                    with col4:
                                        urgency = trade.get('urgency', 'this_week')
                                        urgency_display = {"immediate": "⚡ Now", "within_hours": "🕐 Hours", "this_week": "📅 Week"}
                                        st.metric("⚡ Urgency", urgency_display.get(urgency, urgency))
                                    
                                    # Investment details
                                    investment_amount = trade.get('investment_amount', 0)
                                    target_gain = trade.get('target_gain', 'N/A')
                                    timeline = trade.get('expected_timeline', 'N/A')
                                    total_investment += investment_amount
                                    
                                    col1, col2, col3 = st.columns(3)
                                    with col1:
                                        st.metric("💸 Investment", f"${investment_amount:.2f}")
                                    with col2:
                                        st.metric("🎯 Target Gain", target_gain)
                                    with col3:
                                        st.metric("⏱️ Timeline", timeline)
                                    
                                    # Momentum Reasoning
                                    st.markdown("**🚀 Momentum Analysis:**")
                                    st.info(trade.get('momentum_reason', 'N/A'))
                                    
                                    # Action buttons for buy orders
                                    if action in ['buy', 'add'] and portfolio['cash'] >= investment_amount:
                                        if st.button(f"📝 Pre-fill {symbol} Trade", key=f"prefill_{symbol}_{i}", type="secondary"):
                                            st.session_state['execute_symbol'] = symbol
                                            st.session_state['execute_action'] = action
                                            st.session_state['execute_shares'] = trade.get('fractional_shares', 0)
                                            
                                            # Use buy price range midpoint if available, otherwise target price
                                            buy_range = trade.get('buy_price_range', {})
                                            if buy_range and 'min' in buy_range and 'max' in buy_range:
                                                midpoint_price = (buy_range['min'] + buy_range['max']) / 2
                                                st.session_state['execute_price'] = midpoint_price
                                            else:
                                                st.session_state['execute_price'] = trade.get('target_price', 0)
                                            
                                            st.session_state['execute_reasoning'] = f"AI {action.upper()} #{i+1}: {trade.get('momentum_reason', 'N/A')}"
                                            st.success(f"✅ {symbol} trade pre-filled! Go to Execute Trade tab.")
                                            st.rerun()
                                    elif action == 'buy':
                                        st.warning(f"💰 Insufficient funds for {symbol}: ${investment_amount:.2f} needed")
                                
                                else:  # hold
                                    st.info(f"💡 **Hold Reasoning:** {trade.get('reasoning', 'N/A')}")
                        
                        # Total investment summary
                        if total_investment > 0:
                            st.markdown("---")
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("💰 Total Investment", f"${total_investment:.2f}")
                            with col2:
                                st.metric("💵 Remaining Cash", f"${portfolio['cash'] - total_investment:.2f}")
                            with col3:
                                utilization = (total_investment / portfolio['cash']) * 100
                                st.metric("📊 Cash Utilization", f"{utilization:.1f}%")
                    
                    # Cash Deployment Strategy
                    with st.expander("💰 **Cash Deployment Strategy**"):
                        st.info(decision.get('cash_deployment', 'N/A'))
                    
                    # Weekly Targets
                    with st.expander("🎯 **This Week's Targets**"):
                        st.success(decision.get('weekly_targets', 'N/A'))
                    
                    # Risk Controls
                    with st.expander("🛡️ **Risk Controls & Stops**"):
                        st.warning(decision.get('risk_controls', 'N/A'))
    
    with tab2:
        st.subheader("📝 Execute AI Trade Decision")
        st.markdown("*Manually enter the trade details after executing with your broker*")
        
        col1, col2 = st.columns(2)
        
        with col1:
            symbol = st.text_input("Symbol:", value=st.session_state.get('execute_symbol', ''))
            action = st.selectbox("Action:", ['buy', 'sell'], 
                                index=0 if st.session_state.get('execute_action') == 'buy' else 1)
            shares = st.number_input("Fractional Shares:", min_value=0.001, step=0.001, format="%.3f",
                                   value=st.session_state.get('execute_shares', 1.0))
        
        with col2:
            price = st.number_input("Execution Price:", min_value=0.01, step=0.01,
                                  value=st.session_state.get('execute_price', 1.0))
            trade_date = st.date_input("Trade Date:", value=datetime.now().date())
            reasoning = st.text_area("AI Reasoning:", 
                                   value=st.session_state.get('execute_reasoning', ''))
        
        total_cost = shares * price + 1.0  # Include $1 commission
        
        if action == 'buy':
            st.info(f"💰 Total Cost: ${total_cost:.2f} | Available: ${portfolio['cash']:.2f}")
            can_execute = total_cost <= portfolio['cash']
        else:
            current_shares = portfolio['positions'].get(symbol, {}).get('shares', 0)
            st.info(f"📊 Selling {shares} shares | Current Position: {current_shares}")
            can_execute = shares <= current_shares
        
        if st.button("✅ Execute Trade", type="primary", disabled=not can_execute):
            if symbol and shares > 0 and price > 0:
                # Update portfolio
                if action == 'buy':
                    portfolio['cash'] -= total_cost
                    if symbol not in portfolio['positions']:
                        portfolio['positions'][symbol] = {'shares': 0, 'avg_cost': 0}
                    
                    # Calculate new average cost
                    current_shares = portfolio['positions'][symbol]['shares']
                    current_avg = portfolio['positions'][symbol]['avg_cost']
                    new_total_shares = current_shares + shares
                    new_avg_cost = ((current_shares * current_avg) + (shares * price)) / new_total_shares
                    
                    portfolio['positions'][symbol]['shares'] = new_total_shares
                    portfolio['positions'][symbol]['avg_cost'] = new_avg_cost
                    
                elif action == 'sell':
                    portfolio['cash'] += (shares * price) - 1.0  # Subtract commission
                    portfolio['positions'][symbol]['shares'] -= shares
                    
                    if portfolio['positions'][symbol]['shares'] <= 0:
                        del portfolio['positions'][symbol]
                
                # Save trade
                trade_data = {
                    'date': trade_date.strftime('%Y-%m-%d'),
                    'symbol': symbol,
                    'action': action,
                    'shares': shares,
                    'price': price,
                    'total_cost': total_cost if action == 'buy' else shares * price - 1.0,
                    'ai_reasoning': reasoning
                }
                
                manager.save_trade(trade_data)
                manager.save_portfolio(portfolio)
                
                st.success(f"✅ Trade executed: {action.upper()} {shares} {symbol} @ ${price:.2f}")
                
                # Clear session state
                for key in ['execute_symbol', 'execute_action', 'execute_shares', 'execute_price', 'execute_reasoning']:
                    if key in st.session_state:
                        del st.session_state[key]
                
                st.rerun()
    
    with tab3:
        st.subheader("📊 Current Portfolio")
        
        if portfolio['positions']:
            # Portfolio table
            portfolio_data = []
            for symbol, data in position_values.items():
                portfolio_data.append({
                    'Symbol': symbol,
                    'Shares': data['shares'],
                    'Avg Cost': f"${data['avg_cost']:.2f}",
                    'Current Price': f"${data['current_price']:.2f}",
                    'Position Value': f"${data['position_value']:.2f}",
                    'Unrealized P&L': f"${data['unrealized_pnl']:+.2f}",
                    'Weight': f"{(data['position_value']/total_value)*100:.1f}%"
                })
            
            df_positions = pd.DataFrame(portfolio_data)
            st.dataframe(df_positions, use_container_width=True)
            
            # Portfolio allocation chart
            fig = px.pie(df_positions, values=[float(x[1:-1]) for x in df_positions['Position Value']], 
                        names=df_positions['Symbol'], title="Portfolio Allocation")
            st.plotly_chart(fig, use_container_width=True)
            
        else:
            st.info("💰 Portfolio is 100% cash - Ready for AI's first recommendation!")
    
    with tab4:
        st.subheader("📈 Trade History & Performance")
        
        if not trades_df.empty:
            st.dataframe(trades_df, use_container_width=True)
            
            # Performance over time
            trades_df['date'] = pd.to_datetime(trades_df['date'])
            daily_pnl = trades_df.groupby('date')['total_cost'].sum().cumsum()
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=daily_pnl.index, y=[100] + [100 - x for x in daily_pnl.values], 
                                   mode='lines+markers', name='Portfolio Value'))
            fig.update_layout(title="Portfolio Performance", yaxis_title="Value ($)")
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("📈 No trades yet - waiting for AI's first decision!")

if __name__ == "__main__":
    main()
