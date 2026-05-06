import pytest
from datetime import datetime, timedelta


class TestBatchCheckinAPI:
    def test_batch_checkin_basic_success(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "batchuser1", "name": "Batch User 1"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Batch Office 1",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        batch_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": "BATCH-001",
                "items": [
                    {
                        "user_id": user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "batch-device-001"
                    }
                ]
            }
        )
        
        assert batch_response.status_code == 201
        data = batch_response.json()
        
        assert data["batch_number"] == "BATCH-001"
        assert data["status"] == "completed"
        assert data["is_idempotent"] is False
        
        assert data["summary"]["total_count"] == 1
        assert data["summary"]["success_count"] == 1
        assert data["summary"]["failure_count"] == 0
        assert data["summary"]["exception_count"] == 0
        
        assert len(data["results"]) == 1
        result = data["results"][0]
        assert result["index"] == 0
        assert result["success"] is True
        assert result["error_reason"] is None
        assert result["record_id"] is not None
        assert result["is_in_fence"] is True
        assert result["is_duplicate"] is False
        assert result["has_exception"] is False

    def test_batch_checkin_idempotent(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "batchuser2", "name": "Batch User 2"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Batch Office 2",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        first_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": "BATCH-002",
                "items": [
                    {
                        "user_id": user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "batch-device-002"
                    }
                ]
            }
        )
        
        assert first_response.status_code == 201
        first_data = first_response.json()
        first_record_id = first_data["results"][0]["record_id"]
        
        second_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": "BATCH-002",
                "items": [
                    {
                        "user_id": user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "batch-device-002"
                    }
                ]
            }
        )
        
        assert second_response.status_code == 201
        second_data = second_response.json()
        
        assert second_data["is_idempotent"] is True
        assert second_data["batch_id"] == first_data["batch_id"]
        assert second_data["results"][0]["record_id"] == first_record_id
        
        history_response = client.get(
            f"/api/v1/checkin/history/{user_id}"
        )
        assert history_response.status_code == 200
        history_data = history_response.json()
        assert history_data["summary"]["total_records"] == 1

    def test_batch_checkin_without_batch_number(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "batchuser3", "name": "Batch User 3"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Batch Office 3",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        batch_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "items": [
                    {
                        "user_id": user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "batch-device-003"
                    }
                ]
            }
        )
        
        assert batch_response.status_code == 201
        data = batch_response.json()
        
        assert data["batch_number"] is not None
        assert data["batch_number"].startswith("AUTO-")
        assert data["is_idempotent"] is False
        assert data["summary"]["success_count"] == 1

    def test_batch_checkin_multiple_items(self, client):
        user1_response = client.post(
            "/api/v1/users/",
            json={"username": "batchmulti1", "name": "Batch Multi 1"}
        )
        user1_id = user1_response.json()["id"]
        
        user2_response = client.post(
            "/api/v1/users/",
            json={"username": "batchmulti2", "name": "Batch Multi 2"}
        )
        user2_id = user2_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Multi Batch Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        batch_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": "BATCH-MULTI-001",
                "items": [
                    {
                        "user_id": user1_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "multi-device-001"
                    },
                    {
                        "user_id": user2_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9043,
                        "longitude": 116.4075,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "multi-device-002"
                    }
                ]
            }
        )
        
        assert batch_response.status_code == 201
        data = batch_response.json()
        
        assert data["summary"]["total_count"] == 2
        assert data["summary"]["success_count"] == 2
        assert data["summary"]["failure_count"] == 0
        
        assert len(data["results"]) == 2
        for result in data["results"]:
            assert result["success"] is True
            assert result["is_in_fence"] is True

    def test_batch_checkin_with_failures(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "batchfail", "name": "Batch Fail User"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Fail Batch Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        invalid_user_id = 999999
        invalid_geofence_id = 999999
        
        batch_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": "BATCH-FAIL-001",
                "items": [
                    {
                        "user_id": user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "fail-device-001"
                    },
                    {
                        "user_id": invalid_user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "fail-device-002"
                    },
                    {
                        "user_id": user_id,
                        "geofence_id": invalid_geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "fail-device-003"
                    }
                ]
            }
        )
        
        assert batch_response.status_code == 201
        data = batch_response.json()
        
        assert data["summary"]["total_count"] == 3
        assert data["summary"]["success_count"] == 1
        assert data["summary"]["failure_count"] == 2
        
        assert len(data["results"]) == 3
        
        assert data["results"][0]["success"] is True
        assert data["results"][0]["error_reason"] is None
        
        assert data["results"][1]["success"] is False
        assert "User not found" in data["results"][1]["error_reason"]
        
        assert data["results"][2]["success"] is False
        assert "GeoFence not found" in data["results"][2]["error_reason"]

    def test_batch_checkin_out_of_fence_creates_exception(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "batchoutside", "name": "Batch Outside User"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Small Batch Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 100.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        batch_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": "BATCH-OUTSIDE-001",
                "items": [
                    {
                        "user_id": user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9100,
                        "longitude": 116.4200,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "outside-device-001"
                    }
                ]
            }
        )
        
        assert batch_response.status_code == 201
        data = batch_response.json()
        
        assert data["summary"]["success_count"] == 1
        assert data["summary"]["exception_count"] == 1
        
        result = data["results"][0]
        assert result["success"] is True
        assert result["is_in_fence"] is False
        assert result["has_exception"] is True
        
        exceptions_response = client.get(
            f"/api/v1/checkin/exceptions/{user_id}"
        )
        
        assert exceptions_response.status_code == 200
        exceptions = exceptions_response.json()
        assert len(exceptions) > 0
        
        out_of_fence_exceptions = [
            e for e in exceptions if e["exception_type"] == "out_of_fence"
        ]
        assert len(out_of_fence_exceptions) > 0

    def test_batch_checkin_duplicate_creates_exception(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "batchdup", "name": "Batch Duplicate User"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Duplicate Batch Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        batch_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": "BATCH-DUP-001",
                "items": [
                    {
                        "user_id": user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "dup-device-001"
                    },
                    {
                        "user_id": user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9043,
                        "longitude": 116.4075,
                        "checkin_time": (datetime.now() + timedelta(hours=1)).isoformat(),
                        "device_id": "dup-device-002"
                    }
                ]
            }
        )
        
        assert batch_response.status_code == 201
        data = batch_response.json()
        
        assert data["summary"]["total_count"] == 2
        assert data["summary"]["success_count"] == 2
        assert data["summary"]["exception_count"] == 1
        
        assert data["results"][0]["is_duplicate"] is False
        assert data["results"][0]["has_exception"] is False
        
        assert data["results"][1]["is_duplicate"] is True
        assert data["results"][1]["has_exception"] is True

    def test_get_batch_status_by_id(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "batchstatus", "name": "Batch Status User"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Status Batch Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        batch_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": "BATCH-STATUS-001",
                "items": [
                    {
                        "user_id": user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "status-device-001"
                    }
                ]
            }
        )
        
        batch_id = batch_response.json()["batch_id"]
        
        status_response = client.get(
            f"/api/v1/checkin/batch/{batch_id}"
        )
        
        assert status_response.status_code == 200
        status_data = status_response.json()
        
        assert status_data["batch_id"] == batch_id
        assert status_data["batch_number"] == "BATCH-STATUS-001"
        assert status_data["status"] == "completed"
        assert status_data["summary"]["total_count"] == 1
        assert "created_at" in status_data
        assert "completed_at" in status_data

    def test_get_batch_status_by_number(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "batchbynum", "name": "Batch By Number User"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "By Number Batch Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        batch_number = "BATCH-BYNUM-001"
        
        client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": batch_number,
                "items": [
                    {
                        "user_id": user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "bynum-device-001"
                    }
                ]
            }
        )
        
        status_response = client.get(
            f"/api/v1/checkin/batch/number/{batch_number}"
        )
        
        assert status_response.status_code == 200
        status_data = status_response.json()
        
        assert status_data["batch_number"] == batch_number
        assert status_data["status"] == "completed"

    def test_get_batch_status_not_found(self, client):
        status_response = client.get(
            "/api/v1/checkin/batch/999999"
        )
        
        assert status_response.status_code == 404
        assert "Batch not found" in status_response.json()["detail"]

    def test_get_batch_by_number_not_found(self, client):
        status_response = client.get(
            "/api/v1/checkin/batch/number/NONEXISTENT-123"
        )
        
        assert status_response.status_code == 404
        assert "Batch not found" in status_response.json()["detail"]

    def test_batch_checkin_with_inactive_geofence(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "inactivegeofenceuser", "name": "Inactive Geofence User"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Inactive Batch Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        toggle_response = client.put(
            f"/api/v1/geofences/{geofence_id}/toggle"
        )
        assert toggle_response.status_code == 200
        assert toggle_response.json()["is_active"] is False
        
        batch_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": "BATCH-INACTIVE-001",
                "items": [
                    {
                        "user_id": user_id,
                        "geofence_id": geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "inactive-device-001"
                    }
                ]
            }
        )
        
        assert batch_response.status_code == 201
        data = batch_response.json()
        
        assert data["summary"]["total_count"] == 1
        assert data["summary"]["success_count"] == 0
        assert data["summary"]["failure_count"] == 1
        assert data["summary"]["exception_count"] == 0
        
        assert len(data["results"]) == 1
        result = data["results"][0]
        assert result["success"] is False
        assert "GeoFence is not active" in result["error_reason"]
        assert result["record_id"] is None
        assert result["is_in_fence"] is None
        assert result["is_duplicate"] is None
        assert result["has_exception"] is None

    def test_batch_checkin_mixed_active_inactive_geofences(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "mixedgeofenceuser", "name": "Mixed Geofence User"}
        )
        user_id = user_response.json()["id"]
        
        active_geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Active Batch Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        active_geofence_id = active_geofence_response.json()["id"]
        
        inactive_geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Inactive Batch Office 2",
                "latitude": 39.9043,
                "longitude": 116.4075,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        inactive_geofence_id = inactive_geofence_response.json()["id"]
        
        toggle_response = client.put(
            f"/api/v1/geofences/{inactive_geofence_id}/toggle"
        )
        assert toggle_response.json()["is_active"] is False
        
        batch_response = client.post(
            "/api/v1/checkin/batch/",
            json={
                "batch_number": "BATCH-MIXED-001",
                "items": [
                    {
                        "user_id": user_id,
                        "geofence_id": active_geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "mixed-device-001"
                    },
                    {
                        "user_id": user_id,
                        "geofence_id": inactive_geofence_id,
                        "latitude": 39.9043,
                        "longitude": 116.4075,
                        "checkin_time": datetime.now().isoformat(),
                        "device_id": "mixed-device-002"
                    },
                    {
                        "user_id": user_id,
                        "geofence_id": active_geofence_id,
                        "latitude": 39.9042,
                        "longitude": 116.4074,
                        "checkin_time": (datetime.now() + timedelta(hours=1)).isoformat(),
                        "device_id": "mixed-device-003"
                    }
                ]
            }
        )
        
        assert batch_response.status_code == 201
        data = batch_response.json()
        
        assert data["summary"]["total_count"] == 3
        assert data["summary"]["success_count"] == 2
        assert data["summary"]["failure_count"] == 1
        assert data["summary"]["exception_count"] == 1
        
        assert len(data["results"]) == 3
        
        assert data["results"][0]["success"] is True
        assert data["results"][0]["is_in_fence"] is True
        assert data["results"][0]["is_duplicate"] is False
        
        assert data["results"][1]["success"] is False
        assert "GeoFence is not active" in data["results"][1]["error_reason"]
        
        assert data["results"][2]["success"] is True
        assert data["results"][2]["is_duplicate"] is True
        assert data["results"][2]["has_exception"] is True
