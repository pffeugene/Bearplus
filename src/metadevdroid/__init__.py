"""
MetaDevDroid: AI-powered development assistant using FastAPI, LangChain, and LangGraph.
"""

__version__ = "0.1.0"
__author__ = "MetaDevDroid Team"

from .config import get_settings
from . import orchestrator

__all__ = ["get_settings", "orchestrator"]
