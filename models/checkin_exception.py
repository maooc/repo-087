from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship

from database import Base


class CheckinException(Base):
    __tablename__ = "checkin_exceptions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    geofence_id = Column(Integer, ForeignKey("geofences.id"), nullable=True)
    checkin_record_id = Column(Integer, ForeignKey("checkin_records.id"), nullable=False)
    
    exception_type = Column(String(50), nullable=False)
    reason = Column(Text, nullable=True)
    is_resolved = Column(Integer, default=0)
    resolved_at = Column(DateTime, nullable=True)
    resolved_by = Column(String(50), nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="checkin_exceptions")
    geofence = relationship("GeoFence", back_populates="checkin_exceptions")
    checkin_record = relationship("CheckinRecord", back_populates="exceptions")

    def __repr__(self):
        return f"<CheckinException(id={self.id}, type={self.exception_type})>"
