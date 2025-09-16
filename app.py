#!/usr/bin/env python3
"""
Mobile-Optimized GPT-5 Micro-Cap Trading Dashboard
Streamlit Cloud Deployment Version
"""

import streamlit as st
import os
from pathlib import Path

# Set page config for mobile
st.set_page_config(
    page_title="GPT-5 Micro-Cap Trader",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Import main app
from ai_portfolio_manager import main

if __name__ == "__main__":
    # Add deployment info
    st.sidebar.markdown("---")
    st.sidebar.markdown("🌐 **Deployed Version**")
    st.sidebar.markdown("✅ Mobile Optimized")
    st.sidebar.markdown("🔒 Cloud Secure")
    
    # Run main app
    main()
