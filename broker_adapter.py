import os
import logging
import uuid
from typing import Dict, Optional, Any
from dataclasses import dataclass

# Minimal Alpaca adapter skeleton. Alpaca calls are disabled unless configured.
try:
    import alpaca_trade_api as tradeapi
except Exception:
    tradeapi = None

logger = logging.getLogger(__name__)

@dataclass
class OrderResult:
    """Standardized order result object"""
    id: str
    status: str
    filled_qty: int
    avg_fill_price: float
    symbol: str
    side: str

class SimulatedAccount:
    """In-memory simulated trading account"""
    
    def __init__(self, starting_cash: float, slippage_pct: float = 0.002, commission: float = 1.0):
        self.cash = starting_cash
        self.positions: Dict[str, int] = {}
        self.slippage_pct = slippage_pct
        self.commission = commission
        self.orders: Dict[str, OrderResult] = {}
        
    def get_buying_power(self) -> float:
        return self.cash
        
    def get_position(self, symbol: str) -> int:
        return self.positions.get(symbol, 0)
        
    def get_all_positions(self) -> Dict[str, int]:
        return {k: v for k, v in self.positions.items() if v != 0}
        
    def submit_order(self, symbol: str, qty: int, side: str, order_type: str = 'market', 
                    limit_price: Optional[float] = None, current_price: float = None) -> OrderResult:
        """Submit a simulated order"""
        order_id = f"SIM-{uuid.uuid4().hex[:8]}"
        
        if current_price is None:
            raise ValueError("current_price required for simulated orders")
            
        # Apply slippage
        if side == 'buy':
            fill_price = current_price * (1 + self.slippage_pct)
        else:
            fill_price = current_price * (1 - self.slippage_pct)
            
        # For limit orders, check if we can fill
        if order_type == 'limit' and limit_price:
            if side == 'buy' and fill_price > limit_price:
                # Can't fill - price too high
                result = OrderResult(
                    id=order_id,
                    status='pending',
                    filled_qty=0,
                    avg_fill_price=0.0,
                    symbol=symbol,
                    side=side
                )
                self.orders[order_id] = result
                return result
            elif side == 'sell' and fill_price < limit_price:
                # Can't fill - price too low
                result = OrderResult(
                    id=order_id,
                    status='pending',
                    filled_qty=0,
                    avg_fill_price=0.0,
                    symbol=symbol,
                    side=side
                )
                self.orders[order_id] = result
                return result
        
        # Execute the order
        if side == 'buy':
            total_cost = qty * fill_price + self.commission
            if total_cost > self.cash:
                # Insufficient funds
                result = OrderResult(
                    id=order_id,
                    status='rejected',
                    filled_qty=0,
                    avg_fill_price=0.0,
                    symbol=symbol,
                    side=side
                )
            else:
                self.cash -= total_cost
                self.positions[symbol] = self.positions.get(symbol, 0) + qty
                result = OrderResult(
                    id=order_id,
                    status='filled',
                    filled_qty=qty,
                    avg_fill_price=fill_price,
                    symbol=symbol,
                    side=side
                )
        else:  # sell
            current_position = self.positions.get(symbol, 0)
            if qty > current_position:
                # Can't sell more than we own
                result = OrderResult(
                    id=order_id,
                    status='rejected',
                    filled_qty=0,
                    avg_fill_price=0.0,
                    symbol=symbol,
                    side=side
                )
            else:
                proceeds = qty * fill_price - self.commission
                self.cash += proceeds
                self.positions[symbol] = current_position - qty
                result = OrderResult(
                    id=order_id,
                    status='filled',
                    filled_qty=qty,
                    avg_fill_price=fill_price,
                    symbol=symbol,
                    side=side
                )
                
        self.orders[order_id] = result
        return result

class BrokerAdapter:
    """Enhanced broker adapter with full Alpaca support and simulation mode"""
    
    def __init__(self, cfg: Dict[str, Any]):
        self.cfg = cfg
        self.provider = cfg.get('provider', 'none')
        self.paper = cfg.get('paper', True)
        self.simulate = cfg.get('simulate', False)
        
        # Initialize simulated account if needed
        if self.provider == 'none' or self.simulate:
            starting_cash = cfg.get('starting_cash', 100000.0)
            slippage_pct = cfg.get('slippage_pct', 0.002)
            commission = cfg.get('commission_per_trade', 1.0)
            self.sim_account = SimulatedAccount(starting_cash, slippage_pct, commission)
        else:
            self.sim_account = None

        # Initialize Alpaca API if configured
        if self.provider == 'alpaca' and not self.simulate:
            if tradeapi is None:
                raise RuntimeError('alpaca-trade-api is not installed')
            key = os.getenv(cfg['alpaca']['api_key_env'])
            secret = os.getenv(cfg['alpaca']['secret_env'])
            base_url = cfg['alpaca'].get('base_url', 'https://paper-api.alpaca.markets')
            
            if not key or not secret:
                raise RuntimeError('Alpaca API credentials not found in environment variables')
                
            self.api = tradeapi.REST(key, secret, base_url, api_version='v2')
            logger.info(f"Initialized Alpaca API connection to {base_url}")
        else:
            self.api = None

    def get_cash(self) -> float:
        """Get available cash balance"""
        if self.sim_account:
            return self.sim_account.get_buying_power()
        elif self.api:
            try:
                account = self.api.get_account()
                return float(account.cash)
            except Exception as e:
                logger.error(f"Failed to get cash balance: {e}")
                return 0.0
        return 0.0

    def get_positions(self) -> Dict[str, int]:
        """Get current positions as dict {symbol: qty}"""
        if self.sim_account:
            return self.sim_account.get_all_positions()
        elif self.api:
            try:
                positions = self.api.list_positions()
                return {pos.symbol: int(float(pos.qty)) for pos in positions}
            except Exception as e:
                logger.error(f"Failed to get positions: {e}")
                return {}
        return {}

    def submit_order(self, symbol: str, qty: int, side: str = 'buy', 
                    order_type: str = 'market', time_in_force: str = 'day', 
                    limit_price: Optional[float] = None, current_price: Optional[float] = None) -> OrderResult:
        """Submit an order and return standardized result"""
        
        if self.sim_account:
            return self.sim_account.submit_order(
                symbol=symbol,
                qty=qty,
                side=side,
                order_type=order_type,
                limit_price=limit_price,
                current_price=current_price
            )
        elif self.api:
            try:
                alpaca_order = self.api.submit_order(
                    symbol=symbol,
                    qty=qty,
                    side=side,
                    type=order_type,
                    time_in_force=time_in_force,
                    limit_price=limit_price
                )
                
                # Convert Alpaca order to our standard format
                return OrderResult(
                    id=alpaca_order.id,
                    status=alpaca_order.status,
                    filled_qty=int(float(alpaca_order.filled_qty or 0)),
                    avg_fill_price=float(alpaca_order.filled_avg_price or 0),
                    symbol=symbol,
                    side=side
                )
            except Exception as e:
                logger.error(f"Failed to submit order: {e}")
                return OrderResult(
                    id=f"ERROR-{uuid.uuid4().hex[:8]}",
                    status='rejected',
                    filled_qty=0,
                    avg_fill_price=0.0,
                    symbol=symbol,
                    side=side
                )
        else:
            # No broker configured - return simulation
            return OrderResult(
                id=f"SIM-{symbol}-{uuid.uuid4().hex[:8]}",
                status='filled',
                filled_qty=qty,
                avg_fill_price=current_price or 0.0,
                symbol=symbol,
                side=side
            )

    def get_order_status(self, order_id: str) -> Optional[OrderResult]:
        """Get status of an order by ID"""
        if self.sim_account and order_id in self.sim_account.orders:
            return self.sim_account.orders[order_id]
        elif self.api:
            try:
                order = self.api.get_order(order_id)
                return OrderResult(
                    id=order.id,
                    status=order.status,
                    filled_qty=int(float(order.filled_qty or 0)),
                    avg_fill_price=float(order.filled_avg_price or 0),
                    symbol=order.symbol,
                    side=order.side
                )
            except Exception as e:
                logger.error(f"Failed to get order status: {e}")
                return None
        return None

    def cancel_all(self) -> bool:
        """Cancel all open orders"""
        if self.api:
            try:
                self.api.cancel_all_orders()
                logger.info("Cancelled all open orders")
                return True
            except Exception as e:
                logger.error(f"Failed to cancel orders: {e}")
                return False
        # For simulation, there are no pending orders to cancel
        return True
