from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class CheckinExceptionResponse(BaseModel):
    id: int
    user_id: int
    geofence_id: Optional[int]
    geofence_name: Optional[str]
    checkin_record_id: int
    exception_type: str
    reason: Optional[str]
    is_resolved: int
    resolved_at: Optional[datetime]
    resolved_by: Optional[str]
    created_at: datetime

    class Config:
        from_attributes = True
