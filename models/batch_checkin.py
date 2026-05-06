from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean, Text
from sqlalchemy.orm import relationship

from database import Base


class BatchCheckin(Base):
    __tablename__ = "batch_checkins"

    id = Column(Integer, primary_key=True, index=True)
    batch_number = Column(String(100), unique=True, index=True, nullable=False)
    
    total_count = Column(Integer, default=0)
    success_count = Column(Integer, default=0)
    failure_count = Column(Integer, default=0)
    exception_count = Column(Integer, default=0)
    
    status = Column(String(20), default="processing")
    error_message = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    items = relationship("BatchCheckinItem", back_populates="batch", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<BatchCheckin(batch_number={self.batch_number}, status={self.status})>"


class BatchCheckinItem(Base):
    __tablename__ = "batch_checkin_items"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("batch_checkins.id"), nullable=False)
    checkin_record_id = Column(Integer, ForeignKey("checkin_records.id"), nullable=True)
    
    index = Column(Integer, nullable=False)
    user_id = Column(Integer, nullable=False)
    geofence_id = Column(Integer, nullable=False)
    
    success = Column(Boolean, default=False)
    error_reason = Column(Text, nullable=True)
    
    is_in_fence = Column(Boolean, default=False)
    is_duplicate = Column(Boolean, default=False)
    has_exception = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)

    batch = relationship("BatchCheckin", back_populates="items")
    checkin_record = relationship("CheckinRecord")

    def __repr__(self):
        return f"<BatchCheckinItem(batch_id={self.batch_id}, index={self.index}, success={self.success})>"
