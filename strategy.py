# Enhanced strategy with risk management and transaction costs
import logging
from typing import List, Dict, Any, Optional, Tuple
from openai import OpenAI

from decision_engine import decide
from utils import (
    now_ts, write_trade_log, enforce_position_limits, 
    calculate_qty_from_size_pct, apply_transaction_costs
)
from broker_adapter import BrokerAdapter

logger = logging.getLogger(__name__)

def run_day(symbols: List[str], market_data: Dict[str, Dict], portfolio: Dict[str, Any], 
           config: Dict[str, Any], broker: Optional[BrokerAdapter] = None, 
           openai_client: Optional[OpenAI] = None) -> List[Tuple[str, str, int]]:
    """
    Run trading strategy for one day across multiple symbols
    
    Args:
        symbols: List of stock symbols to trade
        market_data: Dict symbol -> {price, recent_pct_change, avg_vol}
        portfolio: Current portfolio state
        config: Configuration dictionary
        broker: Optional broker adapter for execution
        openai_client: Optional OpenAI client for decisions
        
    Returns:
        List of trades executed as (symbol, action, qty) tuples
    """
    trades = []
    
    # Get transaction cost settings
    slippage_pct = config.get('trade', {}).get('slippage_pct', 0.002)
    commission = config.get('trade', {}).get('commission_per_trade', 1.0)
    
    for symbol in symbols:
        try:
            symbol_data = market_data.get(symbol, {})
            price = symbol_data.get('price')
            
            if not price or price <= 0:
                logger.warning(f"No valid price for {symbol}, skipping")
                continue
                
            # Get trading decision
            decision = decide(symbol, symbol_data, config, openai_client=openai_client)
            
            # Apply risk management constraints
            original_decision = decision.copy()
            decision, override_reason = enforce_position_limits(decision, portfolio, config)
            
            if override_reason:
                logger.info(f"Risk override for {symbol}: {override_reason}")
            
            action = decision.get('action')
            
            if action == 'buy':
                trades.extend(_execute_buy_order(
                    symbol, decision, portfolio, config, broker, 
                    price, slippage_pct, commission
                ))
                
            elif action == 'sell':
                trades.extend(_execute_sell_order(
                    symbol, decision, portfolio, config, broker,
                    price, slippage_pct, commission
                ))
                
            # Log hold decisions too for completeness
            elif action == 'hold':
                logger.debug(f"Hold decision for {symbol}: {decision.get('reason')}")
                
        except Exception as e:
            logger.error(f"Error processing {symbol}: {str(e)}")
            continue
    
    return trades

def _execute_buy_order(symbol: str, decision: Dict[str, Any], portfolio: Dict[str, Any],
                      config: Dict[str, Any], broker: Optional[BrokerAdapter],
                      price: float, slippage_pct: float, commission: float) -> List[Tuple[str, str, int]]:
    """Execute a buy order with proper risk checks and transaction costs"""
    
    cash = portfolio.get('cash', 0)
    size_pct = decision.get('size_pct', 0)
    
    if size_pct <= 0 or cash <= 0:
        return []
    
    # Calculate quantity to buy
    qty = calculate_qty_from_size_pct(size_pct, cash, price)
    
    if qty <= 0:
        logger.debug(f"Buy order for {symbol}: quantity too small ({qty})")
        return []
    
    # Apply transaction costs
    fill_price, total_cost = apply_transaction_costs(
        price, qty, 'buy', slippage_pct, commission
    )
    
    # Final cash check after transaction costs
    if total_cost > cash:
        # Recalculate with smaller quantity
        max_qty = int((cash - commission) / (price * (1 + slippage_pct)))
        if max_qty <= 0:
            logger.warning(f"Insufficient cash for {symbol} after transaction costs")
            return []
        qty = max_qty
        fill_price, total_cost = apply_transaction_costs(
            price, qty, 'buy', slippage_pct, commission
        )
    
    # Execute the order
    try:
        if broker:
            order_result = broker.submit_order(
                symbol=symbol,
                qty=qty,
                side='buy',
                current_price=price
            )
            
            if order_result.status != 'filled':
                logger.warning(f"Buy order for {symbol} not filled: {order_result.status}")
                return []
                
            # Use actual fill price and quantity from broker
            actual_qty = order_result.filled_qty
            actual_price = order_result.avg_fill_price
            actual_cost = actual_qty * actual_price + commission
        else:
            # Simulation mode
            actual_qty = qty
            actual_price = fill_price
            actual_cost = total_cost
        
        # Update portfolio
        portfolio['cash'] -= actual_cost
        portfolio['positions'][symbol] = portfolio['positions'].get(symbol, 0) + actual_qty
        
        # Log the trade
        write_trade_log([
            now_ts(), symbol, 'buy', actual_price, actual_qty, 
            size_pct, decision.get('stop_loss_pct', 0), decision.get('reason', '')
        ])
        
        logger.info(f"Bought {actual_qty} shares of {symbol} at ${actual_price:.2f}")
        return [(symbol, 'buy', actual_qty)]
        
    except Exception as e:
        logger.error(f"Failed to execute buy order for {symbol}: {str(e)}")
        return []

def _execute_sell_order(symbol: str, decision: Dict[str, Any], portfolio: Dict[str, Any],
                       config: Dict[str, Any], broker: Optional[BrokerAdapter],
                       price: float, slippage_pct: float, commission: float) -> List[Tuple[str, str, int]]:
    """Execute a sell order with proper validation and transaction costs"""
    
    current_position = portfolio.get('positions', {}).get(symbol, 0)
    sell_pct = decision.get('size_pct', 1.0)
    
    if current_position <= 0:
        logger.debug(f"No position to sell for {symbol}")
        return []
    
    # Calculate quantity to sell
    qty = int(current_position * sell_pct)
    qty = min(qty, current_position)  # Don't sell more than we own
    
    if qty <= 0:
        return []
    
    # Apply transaction costs
    fill_price, net_proceeds = apply_transaction_costs(
        price, qty, 'sell', slippage_pct, commission
    )
    
    # Execute the order
    try:
        if broker:
            order_result = broker.submit_order(
                symbol=symbol,
                qty=qty,
                side='sell',
                current_price=price
            )
            
            if order_result.status != 'filled':
                logger.warning(f"Sell order for {symbol} not filled: {order_result.status}")
                return []
                
            # Use actual fill price and quantity from broker
            actual_qty = order_result.filled_qty
            actual_price = order_result.avg_fill_price
            actual_proceeds = actual_qty * actual_price - commission
        else:
            # Simulation mode
            actual_qty = qty
            actual_price = fill_price
            actual_proceeds = net_proceeds
        
        # Update portfolio
        portfolio['cash'] += actual_proceeds
        portfolio['positions'][symbol] = current_position - actual_qty
        
        # Remove position if fully sold
        if portfolio['positions'][symbol] <= 0:
            del portfolio['positions'][symbol]
        
        # Log the trade
        write_trade_log([
            now_ts(), symbol, 'sell', actual_price, actual_qty,
            sell_pct, decision.get('stop_loss_pct', 0), decision.get('reason', '')
        ])
        
        logger.info(f"Sold {actual_qty} shares of {symbol} at ${actual_price:.2f}")
        return [(symbol, 'sell', actual_qty)]
        
    except Exception as e:
        logger.error(f"Failed to execute sell order for {symbol}: {str(e)}")
        return []
