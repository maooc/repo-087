from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
import copy

from database import get_db
from models import GeoFence
from schemas import GeoFenceCreate, GeoFenceResponse, GeoFenceUpdate
from core.audit_service import AuditService, AuditResourceType

router = APIRouter()


@router.post("/geofences/", response_model=GeoFenceResponse, status_code=status.HTTP_201_CREATED)
def create_geofence(
    geofence: GeoFenceCreate, 
    db: Session = Depends(get_db),
    x_operator: Optional[str] = Header(None, description="操作人标识，用于审计日志"),
    operator: Optional[str] = None
):
    new_geofence = GeoFence(
        name=geofence.name,
        description=geofence.description,
        latitude=geofence.latitude,
        longitude=geofence.longitude,
        radius=geofence.radius,
        is_active=geofence.is_active,
        fence_type=geofence.fence_type
    )
    
    db.add(new_geofence)
    db.commit()
    db.refresh(new_geofence)
    
    AuditService.log_create(
        db=db,
        resource_type=AuditResourceType.GEOFENCE,
        new_resource=new_geofence,
        operator=operator if operator else x_operator,
        details=f"创建围栏: {new_geofence.name}"
    )
    
    return new_geofence


@router.get("/geofences/", response_model=List[GeoFenceResponse])
def get_geofences(
    is_active: Optional[bool] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    query = db.query(GeoFence)
    
    if is_active is not None:
        query = query.filter(GeoFence.is_active == is_active)
    
    geofences = query.offset(skip).limit(limit).all()
    return geofences


@router.get("/geofences/{geofence_id}", response_model=GeoFenceResponse)
def get_geofence(geofence_id: int, db: Session = Depends(get_db)):
    geofence = db.query(GeoFence).filter(GeoFence.id == geofence_id).first()
    if not geofence:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="GeoFence not found"
        )
    return geofence


@router.put("/geofences/{geofence_id}", response_model=GeoFenceResponse)
def update_geofence(
    geofence_id: int,
    geofence_update: GeoFenceUpdate,
    db: Session = Depends(get_db),
    x_operator: Optional[str] = Header(None, description="操作人标识，用于审计日志"),
    operator: Optional[str] = None
):
    geofence = db.query(GeoFence).filter(GeoFence.id == geofence_id).first()
    if not geofence:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="GeoFence not found"
        )
    
    old_geofence = copy.deepcopy(geofence)
    
    update_data = geofence_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(geofence, key, value)
    
    db.commit()
    db.refresh(geofence)
    
    AuditService.log_update(
        db=db,
        resource_type=AuditResourceType.GEOFENCE,
        old_resource=old_geofence,
        new_resource=geofence,
        operator=operator if operator else x_operator,
        details=f"更新围栏: {geofence.name}"
    )
    
    return geofence


@router.put("/geofences/{geofence_id}/toggle", response_model=GeoFenceResponse)
def toggle_geofence(
    geofence_id: int,
    db: Session = Depends(get_db),
    x_operator: Optional[str] = Header(None, description="操作人标识，用于审计日志"),
    operator: Optional[str] = None
):
    geofence = db.query(GeoFence).filter(GeoFence.id == geofence_id).first()
    if not geofence:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="GeoFence not found"
        )
    
    old_geofence = copy.deepcopy(geofence)
    
    geofence.is_active = not geofence.is_active
    db.commit()
    db.refresh(geofence)
    
    AuditService.log_update(
        db=db,
        resource_type=AuditResourceType.GEOFENCE,
        old_resource=old_geofence,
        new_resource=geofence,
        operator=operator if operator else x_operator,
        details=f"切换围栏状态: {geofence.name}, 状态从 {old_geofence.is_active} 变为 {geofence.is_active}"
    )
    
    return geofence


@router.delete("/geofences/{geofence_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_geofence(
    geofence_id: int, 
    db: Session = Depends(get_db),
    x_operator: Optional[str] = Header(None, description="操作人标识，用于审计日志"),
    operator: Optional[str] = None
):
    geofence = db.query(GeoFence).filter(GeoFence.id == geofence_id).first()
    if not geofence:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="GeoFence not found"
        )
    
    deleted_geofence = copy.deepcopy(geofence)
    
    db.delete(geofence)
    db.commit()
    
    AuditService.log_delete(
        db=db,
        resource_type=AuditResourceType.GEOFENCE,
        deleted_resource=deleted_geofence,
        operator=operator if operator else x_operator,
        details=f"删除围栏: {deleted_geofence.name}"
    )
