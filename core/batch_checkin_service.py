from datetime import datetime
from typing import List, Tuple, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from models import (
    User, GeoFence, CheckinRecord, CheckinException,
    BatchCheckin, BatchCheckinItem
)
from schemas.batch_checkin import (
    BatchCheckinItemRequest, BatchCheckinItemResult,
    BatchCheckinSummary, BatchCheckinResponse
)
from core.checkin_validator import CheckinValidator


class BatchCheckinService:
    def __init__(self, db: Session):
        self.db = db
        self.validator = CheckinValidator()

    def get_existing_batch(self, batch_number: Optional[str]) -> Optional[BatchCheckin]:
        if not batch_number:
            return None
        return self.db.query(BatchCheckin).filter(
            BatchCheckin.batch_number == batch_number
        ).first()

    def create_batch(self, batch_number: Optional[str], total_count: int) -> BatchCheckin:
        batch = BatchCheckin(
            batch_number=batch_number if batch_number else f"AUTO-{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}",
            total_count=total_count,
            status="processing"
        )
        self.db.add(batch)
        self.db.commit()
        self.db.refresh(batch)
        return batch

    def _validate_user(self, user_id: int) -> Tuple[bool, Optional[str]]:
        user = self.db.query(User).filter(User.id == user_id).first()
        if not user:
            return False, "User not found"
        return True, None

    def _validate_geofence(self, geofence_id: int) -> Tuple[bool, Optional[str], Optional[GeoFence]]:
        geofence = self.db.query(GeoFence).filter(GeoFence.id == geofence_id).first()
        if not geofence:
            return False, "GeoFence not found", None
        if not geofence.is_active:
            return False, "GeoFence is not active", None
        return True, None, geofence

    def _get_existing_records(self, user_id: int, geofence_id: int, checkin_date: str) -> List[CheckinRecord]:
        return self.db.query(CheckinRecord).filter(
            CheckinRecord.user_id == user_id,
            CheckinRecord.geofence_id == geofence_id,
            CheckinRecord.checkin_date == checkin_date
        ).all()

    def _create_checkin_record(
        self,
        item: BatchCheckinItemRequest,
        geofence: GeoFence,
        is_in_fence: bool,
        distance: float,
        is_duplicate: bool,
        checkin_date: str
    ) -> CheckinRecord:
        checkin_record = CheckinRecord(
            user_id=item.user_id,
            geofence_id=item.geofence_id,
            latitude=item.latitude,
            longitude=item.longitude,
            checkin_time=item.checkin_time,
            device_id=item.device_id,
            distance_to_center=distance,
            is_in_fence=is_in_fence,
            is_duplicate=is_duplicate,
            checkin_date=checkin_date
        )
        self.db.add(checkin_record)
        self.db.flush()
        return checkin_record

    def _create_exception_if_needed(
        self,
        checkin_record: CheckinRecord,
        is_in_fence: bool,
        is_duplicate: bool
    ) -> Optional[CheckinException]:
        should_create, exception_type, reason = self.validator.should_generate_exception(
            is_in_fence=is_in_fence,
            is_duplicate=is_duplicate
        )
        
        if should_create and exception_type and reason:
            exception = CheckinException(
                user_id=checkin_record.user_id,
                geofence_id=checkin_record.geofence_id,
                checkin_record_id=checkin_record.id,
                exception_type=exception_type,
                reason=reason,
                is_resolved=0
            )
            self.db.add(exception)
            self.db.flush()
            return exception
        return None

    def process_single_item(
        self,
        index: int,
        item: BatchCheckinItemRequest
    ) -> Tuple[BatchCheckinItemResult, bool]:
        result = BatchCheckinItemResult(
            index=index,
            success=False,
            user_id=item.user_id,
            geofence_id=item.geofence_id
        )
        
        has_exception = False
        
        try:
            user_valid, user_error = self._validate_user(item.user_id)
            if not user_valid:
                result.error_reason = user_error
                return result, False
            
            geofence_valid, geofence_error, geofence = self._validate_geofence(item.geofence_id)
            if not geofence_valid:
                result.error_reason = geofence_error
                return result, False
            
            checkin_date = item.checkin_time.strftime("%Y-%m-%d")
            
            existing_records = self._get_existing_records(
                user_id=item.user_id,
                geofence_id=item.geofence_id,
                checkin_date=checkin_date
            )
            
            is_duplicate = self.validator.is_duplicate_checkin(
                user_id=item.user_id,
                geofence_id=item.geofence_id,
                checkin_date=checkin_date,
                existing_records=existing_records
            )
            
            is_in_fence, distance = self.validator.validate_position(
                point_lat=item.latitude,
                point_lon=item.longitude,
                geofence=geofence
            )
            
            checkin_record = self._create_checkin_record(
                item=item,
                geofence=geofence,
                is_in_fence=is_in_fence,
                distance=distance,
                is_duplicate=is_duplicate,
                checkin_date=checkin_date
            )
            
            exception = self._create_exception_if_needed(
                checkin_record=checkin_record,
                is_in_fence=is_in_fence,
                is_duplicate=is_duplicate
            )
            
            if exception:
                has_exception = True
            
            result.success = True
            result.record_id = checkin_record.id
            result.is_in_fence = is_in_fence
            result.is_duplicate = is_duplicate
            result.has_exception = has_exception
            
            return result, has_exception
            
        except Exception as e:
            result.error_reason = str(e)
            return result, False

    def _create_batch_item(
        self,
        batch_id: int,
        result: BatchCheckinItemResult
    ) -> BatchCheckinItem:
        item = BatchCheckinItem(
            batch_id=batch_id,
            checkin_record_id=result.record_id,
            index=result.index,
            user_id=result.user_id,
            geofence_id=result.geofence_id,
            success=result.success,
            error_reason=result.error_reason,
            is_in_fence=result.is_in_fence,
            is_duplicate=result.is_duplicate,
            has_exception=result.has_exception
        )
        self.db.add(item)
        return item

    def process_batch(
        self,
        batch_number: Optional[str],
        items: List[BatchCheckinItemRequest]
    ) -> BatchCheckinResponse:
        existing_batch = self.get_existing_batch(batch_number)
        
        if existing_batch and existing_batch.status == "completed":
            return self._build_response_from_existing_batch(existing_batch, is_idempotent=True)
        
        if existing_batch:
            self.db.query(BatchCheckinItem).filter(
                BatchCheckinItem.batch_id == existing_batch.id
            ).delete()
            self.db.commit()
            batch = existing_batch
            batch.status = "processing"
            batch.total_count = len(items)
        else:
            batch = self.create_batch(batch_number, len(items))
        
        results: List[BatchCheckinItemResult] = []
        success_count = 0
        failure_count = 0
        exception_count = 0
        
        for index, item in enumerate(items):
            result, has_exception = self.process_single_item(index, item)
            results.append(result)
            
            if result.success:
                success_count += 1
            else:
                failure_count += 1
            
            if has_exception:
                exception_count += 1
            
            self._create_batch_item(batch.id, result)
        
        batch.success_count = success_count
        batch.failure_count = failure_count
        batch.exception_count = exception_count
        batch.status = "completed"
        batch.completed_at = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(batch)
        
        summary = BatchCheckinSummary(
            total_count=len(items),
            success_count=success_count,
            failure_count=failure_count,
            exception_count=exception_count
        )
        
        return BatchCheckinResponse(
            batch_id=batch.id,
            batch_number=batch.batch_number,
            status=batch.status,
            is_idempotent=False,
            summary=summary,
            results=results
        )

    def _build_response_from_existing_batch(
        self,
        batch: BatchCheckin,
        is_idempotent: bool
    ) -> BatchCheckinResponse:
        items = self.db.query(BatchCheckinItem).filter(
            BatchCheckinItem.batch_id == batch.id
        ).order_by(BatchCheckinItem.index).all()
        
        results = [
            BatchCheckinItemResult(
                index=item.index,
                success=item.success,
                error_reason=item.error_reason,
                record_id=item.checkin_record_id,
                is_in_fence=item.is_in_fence,
                is_duplicate=item.is_duplicate,
                has_exception=item.has_exception,
                user_id=item.user_id,
                geofence_id=item.geofence_id
            )
            for item in items
        ]
        
        summary = BatchCheckinSummary(
            total_count=batch.total_count,
            success_count=batch.success_count,
            failure_count=batch.failure_count,
            exception_count=batch.exception_count
        )
        
        return BatchCheckinResponse(
            batch_id=batch.id,
            batch_number=batch.batch_number,
            status=batch.status,
            is_idempotent=is_idempotent,
            summary=summary,
            results=results
        )

    def get_batch_status(self, batch_id: int) -> Optional[Dict[str, Any]]:
        batch = self.db.query(BatchCheckin).filter(BatchCheckin.id == batch_id).first()
        if not batch:
            return None
        
        return {
            "batch_id": batch.id,
            "batch_number": batch.batch_number,
            "status": batch.status,
            "summary": BatchCheckinSummary(
                total_count=batch.total_count,
                success_count=batch.success_count,
                failure_count=batch.failure_count,
                exception_count=batch.exception_count
            ),
            "created_at": batch.created_at,
            "completed_at": batch.completed_at
        }

    def get_batch_by_number(self, batch_number: str) -> Optional[Dict[str, Any]]:
        batch = self.get_existing_batch(batch_number)
        if not batch:
            return None
        
        return self.get_batch_status(batch.id)
