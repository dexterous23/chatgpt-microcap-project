import os
import json
import logging
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

import jsonschema

try:
    from openai import OpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OpenAI = None
    OPENAI_AVAILABLE = False

from prompts import get_prompt_for_symbol

# JSON schema for validating OpenAI responses
DECISION_SCHEMA = {
    "type": "object",
    "properties": {
        "weekly_strategy": {"enum": ["aggressive_momentum", "quick_scalping", "swing_trading", "rebalancing"]},
        "momentum_analysis": {"type": "string"},
        "position_review": {"type": "string"},
        "trades": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "symbol": {"type": "string"},
                    "action": {"enum": ["buy", "sell", "add", "trim"]},
                    "fractional_shares": {"type": "number", "minimum": 0},
                    "target_price": {"type": "number", "minimum": 0},
                    "stop_loss_price": {"type": "number", "minimum": 0},
                    "investment_amount": {"type": "number", "minimum": 0},
                    "expected_timeline": {"type": "string"},
                    "target_gain": {"type": "string"},
                    "momentum_reason": {"type": "string"},
                    "urgency": {"enum": ["immediate", "within_hours", "this_week"]}
                },
                "required": ["symbol", "action", "fractional_shares", "target_price", "stop_loss_price", 
                           "investment_amount", "expected_timeline", "target_gain", "momentum_reason", "urgency"]
            }
        },
        "cash_deployment": {"type": "string"},
        "weekly_targets": {"type": "string"},
        "risk_controls": {"type": "string"}
    },
    "required": ["weekly_strategy", "momentum_analysis", "position_review", 
                "trades", "cash_deployment", "weekly_targets", "risk_controls"]
}

# Create logs directory
LOG_DIR = Path('data/llm_logs')
LOG_DIR.mkdir(parents=True, exist_ok=True)

def setup_logging():
    """Setup logging for LLM calls"""
    logging.basicConfig(level=logging.INFO)
    return logging.getLogger(__name__)

def setup_openai_client(config: Dict[str, Any]) -> Optional[OpenAI]:
    """Setup OpenAI client from config"""
    if not OPENAI_AVAILABLE:
        return None
    
    if not config.get('openai', {}).get('use_openai', False):
        return None
    
    api_key_env = config.get('openai', {}).get('api_key_env', 'OPENAI_API_KEY')
    api_key = os.getenv(api_key_env)
    
    if not api_key:
        logging.error(f"OpenAI API key not found in environment variable: {api_key_env}")
        return None
    
    try:
        client = OpenAI(api_key=api_key)
        # Test the client
        client.models.list()
        logging.info("OpenAI client initialized successfully")
        return client
    except Exception as e:
        logging.error(f"Failed to initialize OpenAI client: {e}")
        return None

logger = setup_logging()

def log_llm_call(symbol: str, prompt: str, response: str, validation_result: dict, model: str):
    """Log LLM call details to JSONL file"""
    log_entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'symbol': symbol,
        'model': model,
        'prompt': prompt[:500] + '...' if len(prompt) > 500 else prompt,  # Truncate long prompts
        'response': response,
        'validation_result': validation_result
    }
    
    log_file = LOG_DIR / f"llm_calls_{datetime.utcnow().strftime('%Y%m%d')}.jsonl"
    with open(log_file, 'a') as f:
        f.write(json.dumps(log_entry) + '\n')

def validate_decision(decision_json: str, symbol: str) -> tuple[bool, dict]:
    """Validate OpenAI response against schema"""
    try:
        decision = json.loads(decision_json)
        jsonschema.validate(instance=decision, schema=DECISION_SCHEMA)
        
        # Additional business logic validation
        if decision.get('symbol') != symbol:
            return False, {'error': f'Symbol mismatch: expected {symbol}, got {decision.get("symbol")}'}
        
        return True, decision
    except json.JSONDecodeError as e:
        return False, {'error': f'Invalid JSON: {str(e)}'}
    except jsonschema.ValidationError as e:
        return False, {'error': f'Schema validation failed: {str(e)}'}
    except Exception as e:
        return False, {'error': f'Validation error: {str(e)}'}

def call_openai_with_retries(client: OpenAI, prompt: str, config: dict, max_retries: int = 2) -> tuple[str, bool]:
    """Call OpenAI with retries and temperature adjustment"""
    model = config.get('openai', {}).get('model', 'gpt-4')
    max_tokens = config.get('openai', {}).get('max_tokens', 150)
    initial_temp = config.get('openai', {}).get('temperature', 0.7)
    
    for attempt in range(max_retries + 1):
        try:
            # Adjust temperature down on retries
            temperature = initial_temp if attempt == 0 else 0.0
            
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens,
                temperature=temperature
            )
            
            return response.choices[0].message.content.strip(), True
            
        except Exception as e:
            logger.warning(f"OpenAI call attempt {attempt + 1} failed: {str(e)}")
            if attempt < max_retries:
                time.sleep(1)  # Brief backoff between retries
            else:
                logger.error(f"All OpenAI retry attempts failed: {str(e)}")
                return "", False

def rule_based_decision(symbol: str, symbol_data: dict) -> dict:
    """Fallback rule-based decision logic"""
    recent_change = symbol_data.get('recent_pct_change', 0)
    
    if recent_change < -0.08:
        return {
            'symbol': symbol,
            'action': 'buy',
            'size_pct': 0.05,
            'stop_loss_pct': 0.12,
            'reason': 'Rule-based: oversold on recent move'
        }
    elif recent_change > 0.12:
        return {
            'symbol': symbol,
            'action': 'sell',
            'size_pct': 0.5,
            'stop_loss_pct': 0.05,
            'reason': 'Rule-based: quick run-up'
        }
    else:
        return {
            'symbol': symbol,
            'action': 'hold',
            'size_pct': 0.0,
            'stop_loss_pct': 0.0,
            'reason': 'Rule-based: no signal'
        }

def decide(symbol: str, symbol_data: dict, config: dict, openai_client: Optional[OpenAI] = None) -> dict:
    """
    Main decision function that optionally uses OpenAI or falls back to rules
    
    Args:
        symbol: Stock symbol
        symbol_data: Dict with keys: price, recent_pct_change, avg_vol
        config: Configuration dictionary
        openai_client: Optional OpenAI client instance
        
    Returns:
        Decision dictionary with required fields
    """
    use_openai = config.get('openai', {}).get('use_openai', False)
    
    if use_openai and openai_client:
        try:
            # Build prompt
            prompt = get_prompt_for_symbol(symbol, symbol_data, config)
            
            # Call OpenAI with retries
            response, success = call_openai_with_retries(openai_client, prompt, config)
            
            if success and response:
                # Validate response
                is_valid, result = validate_decision(response, symbol)
                
                # Log the call
                log_llm_call(
                    symbol=symbol,
                    prompt=prompt,
                    response=response,
                    validation_result={'valid': is_valid, 'result': result},
                    model=config.get('openai', {}).get('model', 'gpt-4')
                )
                
                if is_valid:
                    logger.info(f"OpenAI decision for {symbol}: {result['action']}")
                    return result
                else:
                    logger.warning(f"OpenAI returned invalid response for {symbol}: {result.get('error')}")
            else:
                logger.warning(f"OpenAI call failed for {symbol}, using rule-based fallback")
                
        except Exception as e:
            logger.error(f"OpenAI decision engine error for {symbol}: {str(e)}")
    
    # Fall back to rule-based decision
    decision = rule_based_decision(symbol, symbol_data)
    logger.info(f"Rule-based decision for {symbol}: {decision['action']}")
    return decision
