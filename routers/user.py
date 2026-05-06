from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
import copy

from database import get_db
from models import User
from schemas import UserCreate, UserResponse, UserUpdate
from core.audit_service import AuditService, AuditResourceType

router = APIRouter()


@router.post("/users/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    user: UserCreate, 
    db: Session = Depends(get_db),
    x_operator: Optional[str] = Header(None, description="操作人标识，用于审计日志"),
    operator: Optional[str] = None
):
    db_user = db.query(User).filter(User.username == user.username).first()
    if db_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username already registered"
        )
    
    new_user = User(
        username=user.username,
        name=user.name
    )
    
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    AuditService.log_create(
        db=db,
        resource_type=AuditResourceType.USER,
        new_resource=new_user,
        operator=operator if operator else x_operator,
        details=f"创建用户: {new_user.username}"
    )
    
    return new_user


@router.get("/users/", response_model=List[UserResponse])
def get_users(
    skip: int = 0, 
    limit: int = 100, 
    db: Session = Depends(get_db)
):
    users = db.query(User).offset(skip).limit(limit).all()
    return users


@router.get("/users/{user_id}", response_model=UserResponse)
def get_user(user_id: int, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return user


@router.put("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int, 
    user_update: UserUpdate, 
    db: Session = Depends(get_db),
    x_operator: Optional[str] = Header(None, description="操作人标识，用于审计日志"),
    operator: Optional[str] = None
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    old_user = copy.deepcopy(user)
    
    update_data = user_update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(user, key, value)
    
    db.commit()
    db.refresh(user)
    
    AuditService.log_update(
        db=db,
        resource_type=AuditResourceType.USER,
        old_resource=old_user,
        new_resource=user,
        operator=operator if operator else x_operator,
        details=f"更新用户: {user.username}"
    )
    
    return user


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int, 
    db: Session = Depends(get_db),
    x_operator: Optional[str] = Header(None, description="操作人标识，用于审计日志"),
    operator: Optional[str] = None
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    deleted_user = copy.deepcopy(user)
    
    db.delete(user)
    db.commit()
    
    AuditService.log_delete(
        db=db,
        resource_type=AuditResourceType.USER,
        deleted_resource=deleted_user,
        operator=operator if operator else x_operator,
        details=f"删除用户: {deleted_user.username}"
    )
