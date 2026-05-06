from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import and_

from database import get_db
from models.audit_log import AuditLog
from schemas import AuditLogResponse, AuditLogListResponse

router = APIRouter()


@router.get("/audit/logs/", response_model=AuditLogListResponse)
def get_audit_logs(
    operator: Optional[str] = Query(None, description="按操作人筛选"),
    action: Optional[str] = Query(None, description="按操作类型筛选: create/update/delete/resolve_exception/checkin/batch_checkin"),
    resource_type: Optional[str] = Query(None, description="按资源类型筛选: user/geofence/checkin_record/checkin_exception/batch_checkin"),
    resource_id: Optional[int] = Query(None, description="按资源ID筛选"),
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    skip: int = Query(0, ge=0, description="跳过的记录数"),
    limit: int = Query(100, ge=1, le=1000, description="返回的最大记录数"),
    db: Session = Depends(get_db)
):
    query = db.query(AuditLog)
    
    if operator:
        query = query.filter(AuditLog.operator.ilike(f"%{operator}%"))
    
    if action:
        query = query.filter(AuditLog.action == action)
    
    if resource_type:
        query = query.filter(AuditLog.resource_type == resource_type)
    
    if resource_id is not None:
        query = query.filter(AuditLog.resource_id == resource_id)
    
    if start_time:
        query = query.filter(AuditLog.created_at >= start_time)
    
    if end_time:
        query = query.filter(AuditLog.created_at <= end_time)
    
    total = query.count()
    
    logs = query.order_by(
        AuditLog.created_at.desc()
    ).offset(skip).limit(limit).all()
    
    return AuditLogListResponse(
        logs=[AuditLogResponse.model_validate(log) for log in logs],
        total=total,
        skip=skip,
        limit=limit
    )


@router.get("/audit/logs/{log_id}", response_model=AuditLogResponse)
def get_audit_log(
    log_id: int,
    db: Session = Depends(get_db)
):
    log = db.query(AuditLog).filter(AuditLog.id == log_id).first()
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Audit log not found"
        )
    return log


@router.get("/audit/logs/resource/{resource_type}/{resource_id}", response_model=AuditLogListResponse)
def get_audit_logs_by_resource(
    resource_type: str,
    resource_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: Session = Depends(get_db)
):
    query = db.query(AuditLog).filter(
        AuditLog.resource_type == resource_type,
        AuditLog.resource_id == resource_id
    )
    
    total = query.count()
    
    logs = query.order_by(
        AuditLog.created_at.desc()
    ).offset(skip).limit(limit).all()
    
    return AuditLogListResponse(
        logs=[AuditLogResponse.model_validate(log) for log in logs],
        total=total,
        skip=skip,
        limit=limit
    )
