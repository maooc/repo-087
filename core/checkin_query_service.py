from typing import Tuple, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func, and_

from models import CheckinRecord, CheckinException, GeoFence
from schemas import (
    CheckinHistoryQueryParams, 
    CheckinHistorySummary, 
    PaginationInfo,
    CheckinHistoryResponse
)


class CheckinQueryService:
    def __init__(self, db: Session):
        self.db = db

    def build_filter_query(self, user_id: int, params: CheckinHistoryQueryParams):
        query = self.db.query(CheckinRecord).filter(
            CheckinRecord.user_id == user_id
        )

        if params.geofence_id is not None:
            query = query.filter(CheckinRecord.geofence_id == params.geofence_id)

        if params.start_date and params.end_date:
            query = query.filter(
                and_(
                    CheckinRecord.checkin_date >= params.start_date,
                    CheckinRecord.checkin_date <= params.end_date
                )
            )
        elif params.start_date:
            query = query.filter(CheckinRecord.checkin_date >= params.start_date)
        elif params.end_date:
            query = query.filter(CheckinRecord.checkin_date <= params.end_date)

        if params.is_duplicate is not None:
            query = query.filter(CheckinRecord.is_duplicate == params.is_duplicate)

        return query

    def apply_exception_filter(self, query, has_exception: Optional[bool]):
        if has_exception is None:
            return query

        exception_record_ids = self.db.query(
            CheckinException.checkin_record_id
        ).distinct()
        
        if has_exception:
            query = query.filter(CheckinRecord.id.in_(exception_record_ids))
        else:
            query = query.filter(CheckinRecord.id.notin_(exception_record_ids))
        
        return query

    def get_total_count(self, query):
        return query.with_entities(func.count(CheckinRecord.id)).scalar()

    def calculate_summary(self, user_id: int, params: CheckinHistoryQueryParams) -> CheckinHistorySummary:
        base_query = self.build_filter_query(user_id, params)
        base_query = self.apply_exception_filter(base_query, params.has_exception)
        
        total_records = self.get_total_count(base_query)
        
        exception_query = base_query.join(
            CheckinException, CheckinRecord.id == CheckinException.checkin_record_id
        )
        exception_count = exception_query.with_entities(
            func.count(CheckinException.id)
        ).scalar() or 0
        
        in_fence_query = base_query.filter(CheckinRecord.is_in_fence == True)
        in_fence_count = self.get_total_count(in_fence_query)
        
        duplicate_query = base_query.filter(CheckinRecord.is_duplicate == True)
        duplicate_count = self.get_total_count(duplicate_query)
        
        return CheckinHistorySummary(
            total_records=total_records,
            exception_count=exception_count,
            in_fence_count=in_fence_count,
            duplicate_count=duplicate_count
        )

    def build_pagination_info(self, params: CheckinHistoryQueryParams, total: int) -> PaginationInfo:
        return PaginationInfo(
            skip=params.skip,
            limit=params.limit,
            total=total
        )

    def query_records(self, user_id: int, params: CheckinHistoryQueryParams) -> Tuple[
        List[CheckinRecord], CheckinHistorySummary, PaginationInfo
    ]:
        base_query = self.build_filter_query(user_id, params)
        base_query = self.apply_exception_filter(base_query, params.has_exception)
        
        total_count = self.get_total_count(base_query)
        
        records_query = base_query.order_by(
            CheckinRecord.checkin_time.desc()
        ).offset(params.skip).limit(params.limit)
        
        records = records_query.all()
        
        summary = self.calculate_summary(user_id, params)
        pagination = self.build_pagination_info(params, total_count)
        
        return records, summary, pagination

    def convert_to_response(self, records: List[CheckinRecord]) -> List[CheckinHistoryResponse]:
        result = []
        for record in records:
            geofence = self.db.query(GeoFence).filter(
                GeoFence.id == record.geofence_id
            ).first() if record.geofence_id else None
            
            has_exception = self.db.query(CheckinException).filter(
                CheckinException.checkin_record_id == record.id
            ).first() is not None
            
            result.append(CheckinHistoryResponse(
                id=record.id,
                user_id=record.user_id,
                geofence_id=record.geofence_id,
                geofence_name=geofence.name if geofence else None,
                latitude=record.latitude,
                longitude=record.longitude,
                checkin_time=record.checkin_time,
                device_id=record.device_id,
                distance_to_center=record.distance_to_center,
                is_in_fence=record.is_in_fence,
                is_duplicate=record.is_duplicate,
                has_exception=has_exception
            ))
        
        return result
