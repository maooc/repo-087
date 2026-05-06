from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class GeoFenceBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    radius: float = Field(..., gt=0)
    fence_type: str = Field(default="circle", pattern="^(circle|polygon)$")


class GeoFenceCreate(GeoFenceBase):
    is_active: bool = True


class GeoFenceUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    radius: Optional[float] = Field(None, gt=0)
    is_active: Optional[bool] = None
    fence_type: Optional[str] = Field(None, pattern="^(circle|polygon)$")


class GeoFenceResponse(GeoFenceBase):
    id: int
    is_active: bool
    created_at: datetime
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True
