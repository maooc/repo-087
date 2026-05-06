from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime
from sqlalchemy.orm import relationship

from database import Base


class GeoFence(Base):
    __tablename__ = "geofences"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(String(500), nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    radius = Column(Float, nullable=False)
    is_active = Column(Boolean, default=True)
    fence_type = Column(String(20), default="circle")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    checkin_records = relationship("CheckinRecord", back_populates="geofence")
    checkin_exceptions = relationship("CheckinException", back_populates="geofence")

    def __repr__(self):
        return f"<GeoFence(id={self.id}, name={self.name})>"
