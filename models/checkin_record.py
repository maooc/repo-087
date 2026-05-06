from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Boolean
from sqlalchemy.orm import relationship

from database import Base


class CheckinRecord(Base):
    __tablename__ = "checkin_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    geofence_id = Column(Integer, ForeignKey("geofences.id"), nullable=True)
    
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    checkin_time = Column(DateTime, nullable=False)
    device_id = Column(String(100), nullable=True)
    
    distance_to_center = Column(Float, nullable=True)
    is_in_fence = Column(Boolean, default=False)
    is_duplicate = Column(Boolean, default=False)
    checkin_date = Column(String(10), nullable=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="checkin_records")
    geofence = relationship("GeoFence", back_populates="checkin_records")
    exceptions = relationship("CheckinException", back_populates="checkin_record")

    def __repr__(self):
        return f"<CheckinRecord(id={self.id}, user_id={self.user_id})>"
