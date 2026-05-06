import os
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./geofence.db"
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "GeoFence Checkin Service"
    
    class Config:
        case_sensitive = True
        env_file = ".env"


settings = Settings()
