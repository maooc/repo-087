from enum import Enum
from typing import Optional, Dict, Any, List, TypeVar, Generic
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import and_

from models.audit_log import AuditLog


class AuditAction(str, Enum):
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    RESOLVE_EXCEPTION = "resolve_exception"
    CHECKIN = "checkin"
    BATCH_CHECKIN = "batch_checkin"


class AuditResourceType(str, Enum):
    USER = "user"
    GEOFENCE = "geofence"
    CHECKIN_RECORD = "checkin_record"
    CHECKIN_EXCEPTION = "checkin_exception"
    BATCH_CHECKIN = "batch_checkin"


class AuditService:
    DEFAULT_OPERATOR = "system"

    @staticmethod
    def get_operator(operator: Optional[str]) -> str:
        return operator if operator and operator.strip() else AuditService.DEFAULT_OPERATOR

    @staticmethod
    def model_to_dict(model_instance, exclude_fields: List[str] = None) -> Dict[str, Any]:
        exclude = exclude_fields or []
        result = {}
        for column in model_instance.__table__.columns:
            if column.name in exclude:
                continue
            value = getattr(model_instance, column.name)
            if isinstance(value, datetime):
                result[column.name] = value.isoformat()
            else:
                result[column.name] = value
        return result

    @staticmethod
    def compare_dicts(
        old_dict: Optional[Dict[str, Any]], 
        new_dict: Dict[str, Any]
    ) -> Dict[str, Dict[str, Any]]:
        if old_dict is None:
            return {}
        
        changes = {}
        for key in set(old_dict.keys()) | set(new_dict.keys()):
            old_val = old_dict.get(key)
            new_val = new_dict.get(key)
            if old_val != new_val:
                changes[key] = {
                    "old": old_val,
                    "new": new_val
                }
        return changes

    @staticmethod
    def get_changed_fields(changes: Dict[str, Dict[str, Any]]) -> List[str]:
        return list(changes.keys())

    @classmethod
    def log_create(
        cls,
        db: Session,
        resource_type: AuditResourceType,
        new_resource,
        operator: Optional[str] = None,
        details: Optional[str] = None
    ) -> AuditLog:
        new_dict = cls.model_to_dict(new_resource)
        
        audit_log = AuditLog(
            operator=cls.get_operator(operator),
            action=AuditAction.CREATE.value,
            resource_type=resource_type.value,
            resource_id=new_resource.id if hasattr(new_resource, 'id') else None,
            old_value=None,
            new_value=new_dict,
            changed_fields=list(new_dict.keys()),
            details=details
        )
        
        db.add(audit_log)
        db.commit()
        db.refresh(audit_log)
        return audit_log

    @classmethod
    def log_update(
        cls,
        db: Session,
        resource_type: AuditResourceType,
        old_resource,
        new_resource,
        operator: Optional[str] = None,
        details: Optional[str] = None
    ) -> AuditLog:
        old_dict = cls.model_to_dict(old_resource)
        new_dict = cls.model_to_dict(new_resource)
        
        changes = cls.compare_dicts(old_dict, new_dict)
        changed_fields = cls.get_changed_fields(changes)
        
        audit_log = AuditLog(
            operator=cls.get_operator(operator),
            action=AuditAction.UPDATE.value,
            resource_type=resource_type.value,
            resource_id=old_resource.id if hasattr(old_resource, 'id') else None,
            old_value=old_dict,
            new_value=new_dict,
            changed_fields=changed_fields,
            details=details
        )
        
        db.add(audit_log)
        db.commit()
        db.refresh(audit_log)
        return audit_log

    @classmethod
    def log_delete(
        cls,
        db: Session,
        resource_type: AuditResourceType,
        deleted_resource,
        operator: Optional[str] = None,
        details: Optional[str] = None
    ) -> AuditLog:
        old_dict = cls.model_to_dict(deleted_resource)
        
        audit_log = AuditLog(
            operator=cls.get_operator(operator),
            action=AuditAction.DELETE.value,
            resource_type=resource_type.value,
            resource_id=deleted_resource.id if hasattr(deleted_resource, 'id') else None,
            old_value=old_dict,
            new_value=None,
            changed_fields=None,
            details=details
        )
        
        db.add(audit_log)
        db.commit()
        db.refresh(audit_log)
        return audit_log

    @classmethod
    def log_resolve_exception(
        cls,
        db: Session,
        old_exception,
        new_exception,
        operator: Optional[str] = None,
        details: Optional[str] = None
    ) -> AuditLog:
        old_dict = cls.model_to_dict(old_exception)
        new_dict = cls.model_to_dict(new_exception)
        
        changes = cls.compare_dicts(old_dict, new_dict)
        changed_fields = cls.get_changed_fields(changes)
        
        audit_log = AuditLog(
            operator=cls.get_operator(operator),
            action=AuditAction.RESOLVE_EXCEPTION.value,
            resource_type=AuditResourceType.CHECKIN_EXCEPTION.value,
            resource_id=old_exception.id if hasattr(old_exception, 'id') else None,
            old_value=old_dict,
            new_value=new_dict,
            changed_fields=changed_fields,
            details=details
        )
        
        db.add(audit_log)
        db.commit()
        db.refresh(audit_log)
        return audit_log

    @classmethod
    def log_checkin(
        cls,
        db: Session,
        checkin_record,
        operator: Optional[str] = None,
        details: Optional[str] = None
    ) -> AuditLog:
        new_dict = cls.model_to_dict(checkin_record)
        
        audit_log = AuditLog(
            operator=cls.get_operator(operator),
            action=AuditAction.CHECKIN.value,
            resource_type=AuditResourceType.CHECKIN_RECORD.value,
            resource_id=checkin_record.id if hasattr(checkin_record, 'id') else None,
            old_value=None,
            new_value=new_dict,
            changed_fields=list(new_dict.keys()),
            details=details
        )
        
        db.add(audit_log)
        db.commit()
        db.refresh(audit_log)
        return audit_log

    @classmethod
    def log_batch_checkin(
        cls,
        db: Session,
        batch_checkin,
        operator: Optional[str] = None,
        details: Optional[str] = None
    ) -> AuditLog:
        new_dict = cls.model_to_dict(batch_checkin)
        
        audit_log = AuditLog(
            operator=cls.get_operator(operator),
            action=AuditAction.BATCH_CHECKIN.value,
            resource_type=AuditResourceType.BATCH_CHECKIN.value,
            resource_id=batch_checkin.id if hasattr(batch_checkin, 'id') else None,
            old_value=None,
            new_value=new_dict,
            changed_fields=list(new_dict.keys()),
            details=details
        )
        
        db.add(audit_log)
        db.commit()
        db.refresh(audit_log)
        return audit_log
