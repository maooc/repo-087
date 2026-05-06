from datetime import datetime
from typing import Optional, Dict, Any, List
from abc import ABC, abstractmethod

from models import CheckinRecord, CheckinException, GeoFence, User
from database import SessionLocal


class BaseExceptionHandler(ABC):
    @abstractmethod
    def create_exception(
        self,
        user_id: int,
        geofence_id: Optional[int],
        checkin_record_id: int,
        exception_type: str,
        reason: str,
        extra_data: Optional[Dict[str, Any]] = None
    ) -> CheckinException:
        pass

    @abstractmethod
    def resolve_exception(
        self,
        exception_id: int,
        resolved_by: str,
        resolution_notes: Optional[str] = None
    ) -> CheckinException:
        pass

    @abstractmethod
    def get_user_exceptions(
        self,
        user_id: int,
        is_resolved: Optional[int] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[CheckinException]:
        pass


class DatabaseExceptionHandler(BaseExceptionHandler):
    def __init__(self, db_session=None):
        self.db = db_session or SessionLocal()

    def create_exception(
        self,
        user_id: int,
        geofence_id: Optional[int],
        checkin_record_id: int,
        exception_type: str,
        reason: str,
        extra_data: Optional[Dict[str, Any]] = None
    ) -> CheckinException:
        exception = CheckinException(
            user_id=user_id,
            geofence_id=geofence_id,
            checkin_record_id=checkin_record_id,
            exception_type=exception_type,
            reason=reason,
            is_resolved=0
        )
        
        self.db.add(exception)
        self.db.commit()
        self.db.refresh(exception)
        
        return exception

    def resolve_exception(
        self,
        exception_id: int,
        resolved_by: str,
        resolution_notes: Optional[str] = None
    ) -> CheckinException:
        exception = self.db.query(CheckinException).filter(
            CheckinException.id == exception_id
        ).first()
        
        if exception:
            exception.is_resolved = 1
            exception.resolved_at = datetime.utcnow()
            exception.resolved_by = resolved_by
            
            if resolution_notes:
                if exception.reason:
                    exception.reason += f"\n\nResolution Notes: {resolution_notes}"
                else:
                    exception.reason = f"Resolution Notes: {resolution_notes}"
            
            self.db.commit()
            self.db.refresh(exception)
        
        return exception

    def get_user_exceptions(
        self,
        user_id: int,
        is_resolved: Optional[int] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[CheckinException]:
        query = self.db.query(CheckinException).filter(
            CheckinException.user_id == user_id
        )
        
        if is_resolved is not None:
            query = query.filter(CheckinException.is_resolved == is_resolved)
        
        return query.order_by(
            CheckinException.created_at.desc()
        ).offset(offset).limit(limit).all()


class ExceptionHandler:
    _handler: BaseExceptionHandler

    def __init__(self, handler: Optional[BaseExceptionHandler] = None):
        self._handler = handler or DatabaseExceptionHandler()

    def create_exception(
        self,
        user_id: int,
        geofence_id: Optional[int],
        checkin_record_id: int,
        exception_type: str,
        reason: str,
        extra_data: Optional[Dict[str, Any]] = None
    ) -> CheckinException:
        return self._handler.create_exception(
            user_id, geofence_id, checkin_record_id,
            exception_type, reason, extra_data
        )

    def resolve_exception(
        self,
        exception_id: int,
        resolved_by: str,
        resolution_notes: Optional[str] = None
    ) -> CheckinException:
        return self._handler.resolve_exception(
            exception_id, resolved_by, resolution_notes
        )

    def get_user_exceptions(
        self,
        user_id: int,
        is_resolved: Optional[int] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[CheckinException]:
        return self._handler.get_user_exceptions(
            user_id, is_resolved, limit, offset
        )
