from pydantic_settings import BaseSettings
from functools import lru_cache
import os


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # App
    app_name: str = "The Mantraa AI Hub"
    debug: bool = False
    secret_key: str = "change-this-in-production-use-openssl-rand-hex-32"
    
    # Database
    database_url: str = "sqlite+aiosqlite:///./mantraa.db"
    
    # Claude AI
    claude_api_key: str = ""
    claude_model: str = "claude-sonnet-4-20250514"
    
    # Instagram/Facebook
    facebook_app_id: str = ""
    facebook_app_secret: str = ""
    instagram_access_token: str = ""
    instagram_user_id: str = ""
    
    # TikTok
    tiktok_client_key: str = ""
    tiktok_client_secret: str = ""
    tiktok_access_token: str = ""
    
    # Google
    google_client_id: str = ""
    google_client_secret: str = ""
    google_refresh_token: str = ""
    google_location_id: str = ""
    
    # Email (for negative review alerts)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    alert_email: str = ""
    
    # Redis (for background tasks)
    redis_url: str = "redis://localhost:6379/0"
    
    # Business Settings
    business_name: str = "The Mantraa Barcelona"
    website: str = "https://themantraa.com"
    brand_voice: str = "Warm & Welcoming"
    default_hashtags: str = "#TheMantraa #BarcelonaFood #IndianCuisine #FoodieBarcelona"
    default_keywords: str = "authentic, traditional, Barcelona, Indian flavors, spices"
    
    class Config:
        env_file = ".env"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
