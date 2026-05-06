from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, Header
from sqlalchemy.orm import Session
from sqlalchemy import and_
import copy

from database import get_db
from models import User, GeoFence, CheckinRecord, CheckinException
from schemas import (
    CheckinRequest, 
    CheckinResponse, 
    CheckinHistoryResponse,
    CheckinExceptionResponse,
    CheckinHistoryQueryParams,
    CheckinHistoryListResponse,
    BatchCheckinRequest,
    BatchCheckinResponse,
    BatchCheckinStatusResponse
)
from core.distance import DistanceCalculator
from core.checkin_validator import CheckinValidator
from core.exception_handler import ExceptionHandler
from core.checkin_query_service import CheckinQueryService
from core.batch_checkin_service import BatchCheckinService
from core.audit_service import AuditService, AuditResourceType

router = APIRouter()


@router.post("/checkin/", response_model=CheckinResponse, status_code=status.HTTP_201_CREATED)
def create_checkin(
    checkin_request: CheckinRequest,
    db: Session = Depends(get_db),
    x_operator: Optional[str] = Header(None, description="操作人标识，用于审计日志"),
    operator: Optional[str] = None
):
    user = db.query(User).filter(User.id == checkin_request.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    geofence = db.query(GeoFence).filter(GeoFence.id == checkin_request.geofence_id).first()
    if not geofence:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="GeoFence not found"
        )
    
    if not geofence.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="GeoFence is not active"
        )
    
    checkin_date = checkin_request.checkin_time.strftime("%Y-%m-%d")
    
    existing_records = db.query(CheckinRecord).filter(
        CheckinRecord.user_id == checkin_request.user_id,
        CheckinRecord.geofence_id == checkin_request.geofence_id,
        CheckinRecord.checkin_date == checkin_date
    ).all()
    
    validator = CheckinValidator()
    
    is_duplicate = validator.is_duplicate_checkin(
        user_id=checkin_request.user_id,
        geofence_id=checkin_request.geofence_id,
        checkin_date=checkin_date,
        existing_records=existing_records
    )
    
    is_in_fence, distance = validator.validate_position(
        point_lat=checkin_request.latitude,
        point_lon=checkin_request.longitude,
        geofence=geofence
    )
    
    checkin_record = CheckinRecord(
        user_id=checkin_request.user_id,
        geofence_id=checkin_request.geofence_id,
        latitude=checkin_request.latitude,
        longitude=checkin_request.longitude,
        checkin_time=checkin_request.checkin_time,
        device_id=checkin_request.device_id,
        distance_to_center=distance,
        is_in_fence=is_in_fence,
        is_duplicate=is_duplicate,
        checkin_date=checkin_date
    )
    
    db.add(checkin_record)
    db.commit()
    db.refresh(checkin_record)
    
    should_create_exception, exception_type, reason = validator.should_generate_exception(
        is_in_fence=is_in_fence,
        is_duplicate=is_duplicate
    )
    
    exception_info = None
    if should_create_exception and exception_type and reason:
        exception = CheckinException(
            user_id=checkin_request.user_id,
            geofence_id=checkin_request.geofence_id,
            checkin_record_id=checkin_record.id,
            exception_type=exception_type,
            reason=reason,
            is_resolved=0
        )
        db.add(exception)
        db.commit()
        db.refresh(exception)
        exception_info = f"生成异常: {exception_type}"
    
    AuditService.log_checkin(
        db=db,
        checkin_record=checkin_record,
        operator=operator if operator else x_operator,
        details=f"用户 {user.username} 在围栏 {geofence.name} 签到, "
                f"位置: {'围栏内' if is_in_fence else '围栏外'}, "
                f"距离: {distance:.2f}米, "
                f"{'重复签到' if is_duplicate else '正常签到'}" 
                + (f", {exception_info}" if exception_info else "")
    )
    
    return checkin_record


@router.get("/checkin/history/{user_id}", response_model=CheckinHistoryListResponse)
def get_checkin_history(
    user_id: int,
    geofence_id: Optional[int] = Query(None, description="按地理围栏ID筛选"),
    start_date: Optional[str] = Query(None, description="开始日期 (格式: YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="结束日期 (格式: YYYY-MM-DD)"),
    has_exception: Optional[bool] = Query(None, description="按是否有异常筛选"),
    is_duplicate: Optional[bool] = Query(None, description="按是否重复签到筛选"),
    skip: int = Query(0, ge=0, description="跳过的记录数"),
    limit: int = Query(100, ge=1, le=1000, description="返回的最大记录数"),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    query_params = CheckinHistoryQueryParams(
        geofence_id=geofence_id,
        start_date=start_date,
        end_date=end_date,
        has_exception=has_exception,
        is_duplicate=is_duplicate,
        skip=skip,
        limit=limit
    )
    
    query_service = CheckinQueryService(db)
    
    records, summary, pagination = query_service.query_records(user_id, query_params)
    response_records = query_service.convert_to_response(records)
    
    return CheckinHistoryListResponse(
        records=response_records,
        summary=summary,
        pagination=pagination
    )


@router.get("/checkin/exceptions/{user_id}", response_model=List[CheckinExceptionResponse])
def get_checkin_exceptions(
    user_id: int,
    is_resolved: Optional[int] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    query = db.query(CheckinException).filter(
        CheckinException.user_id == user_id
    )
    
    if is_resolved is not None:
        query = query.filter(CheckinException.is_resolved == is_resolved)
    
    exceptions = query.order_by(
        CheckinException.created_at.desc()
    ).offset(skip).limit(limit).all()
    
    result = []
    for exception in exceptions:
        geofence = db.query(GeoFence).filter(GeoFence.id == exception.geofence_id).first()
        
        result.append(CheckinExceptionResponse(
            id=exception.id,
            user_id=exception.user_id,
            geofence_id=exception.geofence_id,
            geofence_name=geofence.name if geofence else None,
            checkin_record_id=exception.checkin_record_id,
            exception_type=exception.exception_type,
            reason=exception.reason,
            is_resolved=exception.is_resolved,
            resolved_at=exception.resolved_at,
            resolved_by=exception.resolved_by,
            created_at=exception.created_at
        ))
    
    return result


@router.put("/checkin/exceptions/{exception_id}/resolve", response_model=CheckinExceptionResponse)
def resolve_checkin_exception(
    exception_id: int,
    resolved_by: str,
    resolution_notes: Optional[str] = None,
    db: Session = Depends(get_db),
    x_operator: Optional[str] = Header(None, description="操作人标识，用于审计日志"),
    operator: Optional[str] = None
):
    exception = db.query(CheckinException).filter(
        CheckinException.id == exception_id
    ).first()
    
    if not exception:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Checkin exception not found"
        )
    
    old_exception = copy.deepcopy(exception)
    
    exception.is_resolved = 1
    exception.resolved_at = datetime.utcnow()
    exception.resolved_by = resolved_by
    
    if resolution_notes:
        if exception.reason:
            exception.reason += f"\n\nResolution Notes: {resolution_notes}"
        else:
            exception.reason = f"Resolution Notes: {resolution_notes}"
    
    db.commit()
    db.refresh(exception)
    
    audit_operator = operator if operator else x_operator
    if not audit_operator:
        audit_operator = resolved_by
    
    AuditService.log_resolve_exception(
        db=db,
        old_exception=old_exception,
        new_exception=exception,
        operator=audit_operator,
        details=f"解决签到异常: 异常类型={exception.exception_type}, 解决人={resolved_by}"
                + (f", 备注={resolution_notes}" if resolution_notes else "")
    )
    
    geofence = db.query(GeoFence).filter(GeoFence.id == exception.geofence_id).first()
    
    return CheckinExceptionResponse(
        id=exception.id,
        user_id=exception.user_id,
        geofence_id=exception.geofence_id,
        geofence_name=geofence.name if geofence else None,
        checkin_record_id=exception.checkin_record_id,
        exception_type=exception.exception_type,
        reason=exception.reason,
        is_resolved=exception.is_resolved,
        resolved_at=exception.resolved_at,
        resolved_by=exception.resolved_by,
        created_at=exception.created_at
    )


@router.post("/checkin/batch/", response_model=BatchCheckinResponse, status_code=status.HTTP_201_CREATED)
def batch_checkin(
    batch_request: BatchCheckinRequest,
    db: Session = Depends(get_db),
    x_operator: Optional[str] = Header(None, description="操作人标识，用于审计日志"),
    operator: Optional[str] = None
):
    from models.batch_checkin import BatchCheckin
    
    service = BatchCheckinService(db)
    
    response = service.process_batch(
        batch_number=batch_request.batch_number,
        items=batch_request.items
    )
    
    batch = db.query(BatchCheckin).filter(BatchCheckin.id == response.batch_id).first()
    
    if batch:
        AuditService.log_batch_checkin(
            db=db,
            batch_checkin=batch,
            operator=operator if operator else x_operator,
            details=f"批量签到: 批次号={batch.batch_number}, "
                    f"总数={batch.total_count}, "
                    f"成功={batch.success_count}, "
                    f"失败={batch.failure_count}, "
                    f"异常={batch.exception_count}"
        )
    
    return response


@router.get("/checkin/batch/{batch_id}", response_model=BatchCheckinStatusResponse)
def get_batch_status(
    batch_id: int,
    db: Session = Depends(get_db)
):
    service = BatchCheckinService(db)
    
    batch_status = service.get_batch_status(batch_id)
    
    if not batch_status:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found"
        )
    
    return BatchCheckinStatusResponse(
        batch_id=batch_status["batch_id"],
        batch_number=batch_status["batch_number"],
        status=batch_status["status"],
        summary=batch_status["summary"],
        created_at=batch_status["created_at"],
        completed_at=batch_status["completed_at"]
    )


@router.get("/checkin/batch/number/{batch_number}", response_model=BatchCheckinStatusResponse)
def get_batch_by_number(
    batch_number: str,
    db: Session = Depends(get_db)
):
    service = BatchCheckinService(db)
    
    batch_status = service.get_batch_by_number(batch_number)
    
    if not batch_status:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Batch not found"
        )
    
    return BatchCheckinStatusResponse(
        batch_id=batch_status["batch_id"],
        batch_number=batch_status["batch_number"],
        status=batch_status["status"],
        summary=batch_status["summary"],
        created_at=batch_status["created_at"],
        completed_at=batch_status["completed_at"]
    )
