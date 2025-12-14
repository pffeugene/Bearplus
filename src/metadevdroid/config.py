"""
Configuration management for MetaDevDroid.
"""

import os
import logging
from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class DatabaseConfig:
    """Database configuration settings."""
    sqlite_path: str = "data/metadevdroid.db"
    chroma_path: str = "data/chroma"
    backup_enabled: bool = True
    backup_interval_hours: int = 24


@dataclass
class EngineConfig:
    """Engineer agent configuration settings."""
    default_language: str = "kotlin"
    safe_mode_default: bool = True
    max_code_chunks: int = 100
    confidence_threshold: float = 0.7
    enable_gradle_validation: bool = True
    kotlin_version: str = "1.9.0"
    java_version: str = "17"


@dataclass
class APIConfig:
    """API configuration settings."""
    host: str = "0.0.0.0"
    port: int = 8000
    reload: bool = False
    cors_origins: list = None
    max_request_size: int = 10 * 1024 * 1024  # 10MB
    
    def __post_init__(self):
        if self.cors_origins is None:
            self.cors_origins = ["*"]


@dataclass
class LangGraphConfig:
    """LangGraph workflow configuration."""
    max_retries: int = 3
    timeout_seconds: int = 300
    checkpoint_interval: int = 10
    enable_monitoring: bool = True
    debug_mode: bool = False


@dataclass
class MemoryConfig:
    """Memory system configuration."""
    embedding_model: str = "all-MiniLM-L6-v2"
    max_chunks_per_blueprint: int = 50
    search_similarity_threshold: float = 0.7
    gc_threshold_hours: int = 168  # 1 week


class Config:
    """Main configuration class for MetaDevDroid."""
    
    def __init__(self, config_file: Optional[str] = None):
        self.database = DatabaseConfig()
        self.engine = EngineConfig()
        self.api = APIConfig()
        self.langgraph = LangGraphConfig()
        self.memory = MemoryConfig()
        
        # Load from environment variables if available
        self._load_from_env()
        
        # Load from config file if provided
        if config_file:
            self._load_from_file(config_file)
    
    def _load_from_env(self):
        """Load configuration from environment variables."""
        # Database
        if os.getenv("METADEVDROID_DB_PATH"):
            self.database.sqlite_path = os.getenv("METADEVDROID_DB_PATH")
        if os.getenv("METADEVDROID_CHROMA_PATH"):
            self.database.chroma_path = os.getenv("METADEVDROID_CHROMA_PATH")
        
        # Engine
        if os.getenv("METADEVDROID_DEFAULT_LANGUAGE"):
            self.engine.default_language = os.getenv("METADEVDROID_DEFAULT_LANGUAGE")
        if os.getenv("METADEVDROID_SAFE_MODE"):
            self.engine.safe_mode_default = os.getenv("METADEVDROID_SAFE_MODE").lower() == "true"
        
        # API
        if os.getenv("METADEVDROID_API_HOST"):
            self.api.host = os.getenv("METADEVDROID_API_HOST")
        if os.getenv("METADEVDROID_API_PORT"):
            self.api.port = int(os.getenv("METADEVDROID_API_PORT"))
        if os.getenv("METADEVDROID_API_RELOAD"):
            self.api.reload = os.getenv("METADEVDROID_API_RELOAD").lower() == "true"
        
        # LangGraph
        if os.getenv("METADEVDROID_LANGGRAPH_DEBUG"):
            self.langgraph.debug_mode = os.getenv("METADEVDROID_LANGGRAPH_DEBUG").lower() == "true"
    
    def _load_from_file(self, config_file: str):
        """Load configuration from file (implement as needed)."""
        # TODO: Implement YAML/JSON config file loading
        pass
    
    def setup_logging(self, level: str = "INFO"):
        """Setup logging configuration."""
        logging.basicConfig(
            level=getattr(logging, level.upper()),
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.StreamHandler(),  # Console
                logging.FileHandler('metadevdroid.log')  # File
            ]
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            "database": self.database.__dict__,
            "engine": self.engine.__dict__,
            "api": self.api.__dict__,
            "langgraph": self.langgraph.__dict__,
            "memory": self.memory.__dict__
        }


# Global configuration instance
config = Config()