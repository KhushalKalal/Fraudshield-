# app/core/production_config.py
import os
import logging
from datetime import datetime

class ProductionConfig:
    """Production configuration settings"""
    
    # Server settings
    PORT = 8001
    HOST = "0.0.0.0"
    WORKERS = 4
    
    # Environment
    ENVIRONMENT = "production"
    DEBUG = False
    
    # Database
    DATABASE_PATH = "data/fraud_detection.db"
    
    # Model path
    MODEL_PATH = "models/fraud_ml_model.pkl"
    
    # Logging
    LOG_LEVEL = logging.INFO
    LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    # Security
    SECRET_KEY = os.getenv("SECRET_KEY", "production-secret-key-change-this")
    
    # Rate limiting
    RATE_LIMIT_PER_MINUTE = 60
    
    @classmethod
    def display_info(cls):
        """Display production configuration"""
        print("\n" + "=" * 60)
        print("📋 PRODUCTION CONFIGURATION")
        print("=" * 60)
        print(f"🌐 Server: http://{cls.HOST}:{cls.PORT}")
        print(f"📊 Dashboard: http://localhost:{cls.PORT}/dashboard")
        print(f"📚 API Docs: http://localhost:{cls.PORT}/docs")
        print(f"⚙️  Workers: {cls.WORKERS}")
        print(f"🔧 Environment: {cls.ENVIRONMENT}")
        print(f"🗄️  Database: {cls.DATABASE_PATH}")
        print(f"🤖 Model: {cls.MODEL_PATH}")
        print(f"📝 Log Level: {logging.getLevelName(cls.LOG_LEVEL)}")
        print("=" * 60)