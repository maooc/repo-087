import pytest
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from database import Base, get_db
from main import app
from models import (
    User, GeoFence, CheckinRecord, CheckinException,
    BatchCheckin, BatchCheckinItem, AuditLog
)

TEST_DATABASE_URL = "sqlite:///./test_audit.db"

engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="module")
def db_session():
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)


class TestAuditLog:
    def test_create_user_generates_audit_log(self, client, db_session):
        response = client.post(
            "/api/v1/users/",
            json={"username": "audituser1", "name": "Audit User 1"},
            headers={"X-Operator": "test_admin"}
        )
        
        assert response.status_code == 201
        user_id = response.json()["id"]
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "user",
            AuditLog.resource_id == user_id
        ).all()
        
        assert len(audit_logs) == 1
        log = audit_logs[0]
        assert log.action == "create"
        assert log.operator == "test_admin"
        assert log.resource_type == "user"
        assert log.resource_id == user_id
        assert log.old_value is None
        assert log.new_value is not None
        assert log.new_value["username"] == "audituser1"
        assert "username" in log.changed_fields

    def test_create_user_without_operator_uses_default(self, client, db_session):
        response = client.post(
            "/api/v1/users/",
            json={"username": "audituser2", "name": "Audit User 2"}
        )
        
        assert response.status_code == 201
        user_id = response.json()["id"]
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "user",
            AuditLog.resource_id == user_id
        ).all()
        
        assert len(audit_logs) == 1
        log = audit_logs[0]
        assert log.operator == "system"

    def test_update_user_generates_audit_log_with_changes(self, client, db_session):
        create_response = client.post(
            "/api/v1/users/",
            json={"username": "audituser3", "name": "Original Name"},
            headers={"X-Operator": "admin1"}
        )
        user_id = create_response.json()["id"]
        
        update_response = client.put(
            f"/api/v1/users/{user_id}",
            json={"name": "Updated Name"},
            headers={"X-Operator": "admin2"}
        )
        
        assert update_response.status_code == 200
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "user",
            AuditLog.resource_id == user_id
        ).order_by(AuditLog.created_at).all()
        
        assert len(audit_logs) == 2
        
        update_log = audit_logs[1]
        assert update_log.action == "update"
        assert update_log.operator == "admin2"
        assert update_log.old_value is not None
        assert update_log.new_value is not None
        assert update_log.old_value["name"] == "Original Name"
        assert update_log.new_value["name"] == "Updated Name"
        assert "name" in update_log.changed_fields

    def test_delete_user_generates_audit_log(self, client, db_session):
        create_response = client.post(
            "/api/v1/users/",
            json={"username": "audituser4", "name": "To Delete"},
            headers={"X-Operator": "creator"}
        )
        user_id = create_response.json()["id"]
        
        delete_response = client.delete(
            f"/api/v1/users/{user_id}",
            headers={"X-Operator": "deleter"}
        )
        
        assert delete_response.status_code == 204
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "user",
            AuditLog.resource_id == user_id
        ).order_by(AuditLog.created_at).all()
        
        assert len(audit_logs) == 2
        
        delete_log = audit_logs[1]
        assert delete_log.action == "delete"
        assert delete_log.operator == "deleter"
        assert delete_log.old_value is not None
        assert delete_log.new_value is None
        assert delete_log.old_value["username"] == "audituser4"

    def test_create_geofence_generates_audit_log(self, client, db_session):
        response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Audit Test Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            },
            headers={"X-Operator": "geofence_admin"}
        )
        
        assert response.status_code == 201
        geofence_id = response.json()["id"]
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "geofence",
            AuditLog.resource_id == geofence_id
        ).all()
        
        assert len(audit_logs) == 1
        log = audit_logs[0]
        assert log.action == "create"
        assert log.operator == "geofence_admin"
        assert log.new_value["name"] == "Audit Test Office"

    def test_toggle_geofence_generates_audit_log(self, client, db_session):
        create_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Toggle Test Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            },
            headers={"X-Operator": "creator"}
        )
        geofence_id = create_response.json()["id"]
        
        toggle_response = client.put(
            f"/api/v1/geofences/{geofence_id}/toggle",
            headers={"X-Operator": "toggler"}
        )
        
        assert toggle_response.status_code == 200
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "geofence",
            AuditLog.resource_id == geofence_id
        ).order_by(AuditLog.created_at).all()
        
        assert len(audit_logs) == 2
        
        toggle_log = audit_logs[1]
        assert toggle_log.action == "update"
        assert toggle_log.operator == "toggler"
        assert "is_active" in toggle_log.changed_fields

    def test_checkin_generates_audit_log(self, client, db_session):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "checkin_audit_user", "name": "Checkin Audit User"},
            headers={"X-Operator": "admin"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Checkin Audit Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            },
            headers={"X-Operator": "admin"}
        )
        geofence_id = geofence_response.json()["id"]
        
        checkin_response = client.post(
            "/api/v1/checkin/",
            json={
                "user_id": user_id,
                "geofence_id": geofence_id,
                "latitude": 39.9042,
                "longitude": 116.4074,
                "checkin_time": datetime.now().isoformat(),
                "device_id": "audit-device-001"
            },
            headers={"X-Operator": "checkin_operator"}
        )
        
        assert checkin_response.status_code == 201
        checkin_id = checkin_response.json()["id"]
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "checkin_record",
            AuditLog.resource_id == checkin_id
        ).all()
        
        assert len(audit_logs) == 1
        log = audit_logs[0]
        assert log.action == "checkin"
        assert log.operator == "checkin_operator"
        assert log.new_value is not None

    def test_query_audit_logs_api(self, client, db_session):
        for i in range(3):
            client.post(
                "/api/v1/users/",
                json={"username": f"queryuser{i}", "name": f"Query User {i}"},
                headers={"X-Operator": "query_tester"}
            )
        
        logs_response = client.get(
            "/api/v1/audit/logs/?operator=query_tester&limit=10"
        )
        
        assert logs_response.status_code == 200
        data = logs_response.json()
        
        assert "logs" in data
        assert "total" in data
        assert data["total"] >= 3
        assert len(data["logs"]) >= 3
        
        for log in data["logs"]:
            assert "id" in log
            assert "action" in log
            assert "resource_type" in log
            assert "created_at" in log

    def test_query_audit_logs_by_resource(self, client, db_session):
        create_response = client.post(
            "/api/v1/users/",
            json={"username": "resourceuser", "name": "Resource User"},
            headers={"X-Operator": "resource_tester"}
        )
        user_id = create_response.json()["id"]
        
        client.put(
            f"/api/v1/users/{user_id}",
            json={"name": "Updated Resource User"},
            headers={"X-Operator": "resource_tester"}
        )
        
        logs_response = client.get(
            f"/api/v1/audit/logs/resource/user/{user_id}"
        )
        
        assert logs_response.status_code == 200
        data = logs_response.json()
        
        assert data["total"] >= 2
        actions = [log["action"] for log in data["logs"]]
        assert "create" in actions
        assert "update" in actions

    def test_operator_parameter_priority(self, client, db_session):
        response = client.post(
            "/api/v1/users/",
            json={"username": "priorityuser", "name": "Priority User"},
            headers={"X-Operator": "header_operator"},
            params={"operator": "param_operator"}
        )
        
        assert response.status_code == 201
        user_id = response.json()["id"]
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "user",
            AuditLog.resource_id == user_id
        ).all()
        
        assert len(audit_logs) == 1
        log = audit_logs[0]
        assert log.operator == "param_operator"

    def test_update_geofence_generates_audit_log(self, client, db_session):
        create_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Update Test Office",
                "description": "Original description",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            },
            headers={"X-Operator": "creator"}
        )
        geofence_id = create_response.json()["id"]
        original_radius = create_response.json()["radius"]
        original_name = create_response.json()["name"]
        
        update_response = client.put(
            f"/api/v1/geofences/{geofence_id}",
            json={
                "name": "Updated Office Name",
                "radius": 1000.0,
                "description": "Updated description"
            },
            headers={"X-Operator": "updater"}
        )
        
        assert update_response.status_code == 200
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "geofence",
            AuditLog.resource_id == geofence_id
        ).order_by(AuditLog.created_at).all()
        
        assert len(audit_logs) == 2
        
        update_log = audit_logs[1]
        assert update_log.action == "update"
        assert update_log.operator == "updater"
        assert update_log.old_value is not None
        assert update_log.new_value is not None
        
        assert update_log.old_value["name"] == original_name
        assert update_log.old_value["radius"] == original_radius
        assert update_log.old_value["description"] == "Original description"
        
        assert update_log.new_value["name"] == "Updated Office Name"
        assert update_log.new_value["radius"] == 1000.0
        assert update_log.new_value["description"] == "Updated description"
        
        assert "name" in update_log.changed_fields
        assert "radius" in update_log.changed_fields
        assert "description" in update_log.changed_fields

    def test_delete_geofence_generates_audit_log(self, client, db_session):
        create_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Delete Test Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            },
            headers={"X-Operator": "creator"}
        )
        geofence_id = create_response.json()["id"]
        geofence_name = create_response.json()["name"]
        
        delete_response = client.delete(
            f"/api/v1/geofences/{geofence_id}",
            headers={"X-Operator": "deleter"}
        )
        
        assert delete_response.status_code == 204
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "geofence",
            AuditLog.resource_id == geofence_id
        ).order_by(AuditLog.created_at).all()
        
        assert len(audit_logs) == 2
        
        delete_log = audit_logs[1]
        assert delete_log.action == "delete"
        assert delete_log.operator == "deleter"
        assert delete_log.old_value is not None
        assert delete_log.new_value is None
        assert delete_log.old_value["name"] == geofence_name
        assert delete_log.old_value["id"] == geofence_id

    def test_resolve_exception_generates_audit_log(self, client, db_session):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "exceptionuser", "name": "Exception User"},
            headers={"X-Operator": "admin"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Exception Test Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 100.0,
                "is_active": True,
                "fence_type": "circle"
            },
            headers={"X-Operator": "admin"}
        )
        geofence_id = geofence_response.json()["id"]
        
        checkin_response = client.post(
            "/api/v1/checkin/",
            json={
                "user_id": user_id,
                "geofence_id": geofence_id,
                "latitude": 40.0000,
                "longitude": 117.0000,
                "checkin_time": datetime.now().isoformat(),
                "device_id": "exception-device"
            },
            headers={"X-Operator": "checkin_user"}
        )
        
        assert checkin_response.status_code == 201
        
        exceptions_response = client.get(
            f"/api/v1/checkin/exceptions/{user_id}?is_resolved=0"
        )
        assert exceptions_response.status_code == 200
        exceptions = exceptions_response.json()
        assert len(exceptions) > 0
        
        exception_id = exceptions[0]["id"]
        original_is_resolved = exceptions[0]["is_resolved"]
        original_resolved_by = exceptions[0]["resolved_by"]
        
        resolve_response = client.put(
            f"/api/v1/checkin/exceptions/{exception_id}/resolve?resolved_by=resolver_admin&resolution_notes=用户位置异常已核实，予以通过",
            headers={"X-Operator": "audit_resolver"}
        )
        
        assert resolve_response.status_code == 200
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "checkin_exception",
            AuditLog.resource_id == exception_id
        ).order_by(AuditLog.created_at).all()
        
        assert len(audit_logs) == 1
        
        resolve_log = audit_logs[0]
        assert resolve_log.action == "resolve_exception"
        assert resolve_log.operator == "audit_resolver"
        assert resolve_log.resource_type == "checkin_exception"
        assert resolve_log.resource_id == exception_id
        assert resolve_log.old_value is not None
        assert resolve_log.new_value is not None
        
        assert resolve_log.old_value["is_resolved"] == original_is_resolved
        assert resolve_log.old_value["resolved_by"] == original_resolved_by
        
        assert resolve_log.new_value["is_resolved"] == 1
        assert resolve_log.new_value["resolved_by"] == "resolver_admin"
        
        assert "is_resolved" in resolve_log.changed_fields
        assert "resolved_at" in resolve_log.changed_fields
        assert "resolved_by" in resolve_log.changed_fields
        assert "reason" in resolve_log.changed_fields

    def test_batch_checkin_generates_audit_log(self, client, db_session):
        user1_response = client.post(
            "/api/v1/users/",
            json={"username": "batchuser1", "name": "Batch User 1"},
            headers={"X-Operator": "admin"}
        )
        user1_id = user1_response.json()["id"]
        
        user2_response = client.post(
            "/api/v1/users/",
            json={"username": "batchuser2", "name": "Batch User 2"},
            headers={"X-Operator": "admin"}
        )
        user2_id = user2_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Batch Checkin Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            },
            headers={"X-Operator": "admin"}
        )
        geofence_id = geofence_response.json()["id"]
        
        batch_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": "BATCH-AUDIT-001",
                "items": [
                    {
                        "user_id": user1_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "batch-device-1"
                    },
                    {
                        "user_id": user2_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9043,
                        "longitude": 116.4075,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "batch-device-2"
                    }
                ]
            },
            headers={"X-Operator": "batch_operator"}
        )
        
        assert batch_response.status_code == 201
        batch_data = batch_response.json()
        batch_id = batch_data["batch_id"]
        
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.resource_type == "batch_checkin",
            AuditLog.resource_id == batch_id
        ).all()
        
        assert len(audit_logs) == 1
        
        batch_log = audit_logs[0]
        assert batch_log.action == "batch_checkin"
        assert batch_log.operator == "batch_operator"
        assert batch_log.resource_type == "batch_checkin"
        assert batch_log.resource_id == batch_id
        assert batch_log.old_value is None
        assert batch_log.new_value is not None
        
        assert batch_log.new_value["batch_number"] == "BATCH-AUDIT-001"
        assert batch_log.new_value["total_count"] == 2
        assert batch_log.new_value["success_count"] == 2
        assert batch_log.new_value["status"] == "completed"
