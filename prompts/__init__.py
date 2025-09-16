from pathlib import Path

def get_prompt_for_symbol(symbol, symbol_data, config):
    tpl = Path('prompts/prompt_template.txt').read_text()
    # Append symbol data in JSON format
    import json
    return tpl + '\n\n' + json.dumps({'symbol':symbol,'data':symbol_data}, default=str)
