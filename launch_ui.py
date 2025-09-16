#!/usr/bin/env python3
"""
Safe UI Launcher for ChatGPT Micro-Cap Trading Dashboard
Reads API key from environment - safe for GitHub
"""

import subprocess
import sys
import webbrowser
import time
import os
from pathlib import Path
import threading

def launch_dashboard():
    """Launch the Streamlit dashboard"""
    
    print("🚀 Launching ChatGPT Micro-Cap Trading Dashboard...")
    print("🌐 The web interface will open automatically")
    print("📊 Dashboard URL: http://localhost:8501")
    print("\n" + "="*60)
    print("  THE $100 MICRO-CAP EXPERIMENT")
    print("  AI-Powered Trading Dashboard")
    print("="*60)
    print("\n✅ Features available:")
    print("   • Real-time portfolio tracking")
    print("   • AI decision analysis") 
    print("   • Trade history and performance")
    print("   • Micro-cap stock screener")
    print("   • Live trading controls")
    print("\n🔧 Controls:")
    print("   • Press Ctrl+C to stop the dashboard")
    print("   • Refresh browser to update data")
    print("\n⚡ Starting dashboard...")
    
    # Check if dashboard file exists
    dashboard_file = Path("ai_portfolio_manager.py")
    if not dashboard_file.exists():
        print("❌ Error: ai_portfolio_manager.py not found!")
        print("Please ensure you're in the correct directory.")
        return
    
    try:
        # Ensure API key is set - read from environment
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            print("❌ Error: OPENAI_API_KEY environment variable not set!")
            print("Please set it before launching the dashboard:")
            print("   export OPENAI_API_KEY='your-actual-key'")
            return

        env = os.environ.copy()
        env['OPENAI_API_KEY'] = api_key
        
        # Launch Streamlit with environment
        cmd = [sys.executable, "-m", "streamlit", "run", "ai_portfolio_manager.py", "--server.port=8501"]
        
        # Open browser after a short delay
        def open_browser():
            time.sleep(3)
            webbrowser.open("http://localhost:8501")

        browser_thread = threading.Thread(target=open_browser)
        browser_thread.daemon = True
        browser_thread.start()

        # Run Streamlit with proper environment
        subprocess.run(cmd, env=env)

    except KeyboardInterrupt:
        print("\n\n👋 Dashboard stopped by user")
    except Exception as e:
        print(f"\n❌ Error launching dashboard: {e}")
        print("\n💡 Try manually running:")
        print("   streamlit run ai_portfolio_manager.py")

if __name__ == "__main__":
    launch_dashboard()
