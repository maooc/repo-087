import pytest
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from models import User, GeoFence, CheckinRecord, CheckinException
from core.checkin_validator import CheckinValidator, CircleCheckinValidator
from core.distance import DistanceCalculator


class TestCheckinValidator:
    @pytest.fixture
    def validator(self):
        return CheckinValidator()

    @pytest.fixture
    def test_geofence(self, db_session):
        geofence = GeoFence(
            name="Test Office",
            description="Test office location",
            latitude=39.9042,
            longitude=116.4074,
            radius=500.0,
            is_active=True,
            fence_type="circle"
        )
        db_session.add(geofence)
        db_session.commit()
        db_session.refresh(geofence)
        return geofence

    def test_validate_position_inside_fence(self, validator, test_geofence):
        point_lat = 39.9042
        point_lon = 116.4074
        
        is_inside, distance = validator.validate_position(
            point_lat, point_lon, test_geofence
        )
        
        assert is_inside is True
        assert distance < test_geofence.radius

    def test_validate_position_outside_fence(self, validator, test_geofence):
        point_lat = 39.9100
        point_lon = 116.4200
        
        is_inside, distance = validator.validate_position(
            point_lat, point_lon, test_geofence
        )
        
        assert is_inside is False
        assert distance > test_geofence.radius

    def test_is_duplicate_checkin_with_existing_record(self, validator, db_session):
        user_id = 1
        geofence_id = 1
        checkin_date = "2026-04-29"
        
        existing_record = CheckinRecord(
            user_id=user_id,
            geofence_id=geofence_id,
            latitude=39.9042,
            longitude=116.4074,
            checkin_time=datetime.now(),
            checkin_date=checkin_date,
            is_duplicate=False
        )
        
        is_duplicate = validator.is_duplicate_checkin(
            user_id=user_id,
            geofence_id=geofence_id,
            checkin_date=checkin_date,
            existing_records=[existing_record]
        )
        
        assert is_duplicate is True

    def test_is_duplicate_checkin_without_existing_record(self, validator):
        user_id = 1
        geofence_id = 1
        checkin_date = "2026-04-29"
        
        is_duplicate = validator.is_duplicate_checkin(
            user_id=user_id,
            geofence_id=geofence_id,
            checkin_date=checkin_date,
            existing_records=[]
        )
        
        assert is_duplicate is False

    def test_should_generate_exception_duplicate(self, validator):
        should_generate, exception_type, reason = validator.should_generate_exception(
            is_in_fence=True,
            is_duplicate=True
        )
        
        assert should_generate is True
        assert exception_type == "duplicate_checkin"
        assert "already checked in" in reason

    def test_should_generate_exception_out_of_fence(self, validator):
        should_generate, exception_type, reason = validator.should_generate_exception(
            is_in_fence=False,
            is_duplicate=False
        )
        
        assert should_generate is True
        assert exception_type == "out_of_fence"
        assert "outside the geofence" in reason

    def test_should_not_generate_exception_normal(self, validator):
        should_generate, exception_type, reason = validator.should_generate_exception(
            is_in_fence=True,
            is_duplicate=False
        )
        
        assert should_generate is False
        assert exception_type is None
        assert reason is None


class TestCheckinAPI:
    def test_create_user(self, client):
        response = client.post(
            "/api/v1/users/",
            json={"username": "newuser", "name": "New User"}
        )
        
        assert response.status_code == 201
        data = response.json()
        assert data["username"] == "newuser"
        assert "id" in data

    def test_create_geofence(self, client):
        response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Test Office",
                "description": "Test location",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Test Office"
        assert data["is_active"] is True

    def test_checkin_inside_fence(self, client, db_session):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "checkinuser", "name": "Checkin User"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Checkin Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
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
                "device_id": "test-device-001"
            }
        )
        
        assert checkin_response.status_code == 201
        data = checkin_response.json()
        assert data["is_in_fence"] is True
        assert data["is_duplicate"] is False

    def test_checkin_outside_fence_creates_exception(self, client, db_session):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "outsideuser", "name": "Outside User"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Outside Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 100.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        checkin_response = client.post(
            "/api/v1/checkin/",
            json={
                "user_id": user_id,
                "geofence_id": geofence_id,
                "latitude": 39.9100,
                "longitude": 116.4200,
                "checkin_time": datetime.now().isoformat(),
                "device_id": "test-device-002"
            }
        )
        
        assert checkin_response.status_code == 201
        checkin_data = checkin_response.json()
        assert checkin_data["is_in_fence"] is False
        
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

    def test_duplicate_checkin_creates_exception(self, client, db_session):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "dupuser", "name": "Duplicate User"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Duplicate Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        first_checkin = client.post(
            "/api/v1/checkin/",
            json={
                "user_id": user_id,
                "geofence_id": geofence_id,
                "latitude": 39.9042,
                "longitude": 116.4074,
                "checkin_time": datetime.now().isoformat(),
                "device_id": "test-device-003"
            }
        )
        assert first_checkin.status_code == 201
        
        second_checkin = client.post(
            "/api/v1/checkin/",
            json={
                "user_id": user_id,
                "geofence_id": geofence_id,
                "latitude": 39.9043,
                "longitude": 116.4075,
                "checkin_time": (datetime.now() + timedelta(hours=1)).isoformat(),
                "device_id": "test-device-003"
            }
        )
        
        assert second_checkin.status_code == 201
        second_data = second_checkin.json()
        assert second_data["is_duplicate"] is True
        
        exceptions_response = client.get(
            f"/api/v1/checkin/exceptions/{user_id}"
        )
        
        assert exceptions_response.status_code == 200
        exceptions = exceptions_response.json()
        
        duplicate_exceptions = [
            e for e in exceptions if e["exception_type"] == "duplicate_checkin"
        ]
        assert len(duplicate_exceptions) > 0

    def test_get_checkin_history(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "historyuser", "name": "History User"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "History Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        client.post(
            "/api/v1/checkin/",
            json={
                "user_id": user_id,
                "geofence_id": geofence_id,
                "latitude": 39.9042,
                "longitude": 116.4074,
                "checkin_time": datetime.now().isoformat(),
                "device_id": "test-device-004"
            }
        )
        
        history_response = client.get(
            f"/api/v1/checkin/history/{user_id}"
        )
        
        assert history_response.status_code == 200
        data = history_response.json()
        
        assert "records" in data
        assert "summary" in data
        assert "pagination" in data
        assert len(data["records"]) > 0
        assert "geofence_name" in data["records"][0]
        assert data["summary"]["total_records"] >= 1

    def test_toggle_geofence(self, client):
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Toggle Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        assert geofence_response.json()["is_active"] is True
        
        toggle_response = client.put(
            f"/api/v1/geofences/{geofence_id}/toggle"
        )
        
        assert toggle_response.status_code == 200
        assert toggle_response.json()["is_active"] is False
        
        toggle_response2 = client.put(
            f"/api/v1/geofences/{geofence_id}/toggle"
        )
        
        assert toggle_response2.status_code == 200
        assert toggle_response2.json()["is_active"] is True


class TestAdvancedCheckinHistory:
    def create_test_data(self, client, user_id: int, geofence_id: int, checkin_date: str, is_duplicate: bool = False, is_in_fence: bool = True):
        from datetime import datetime, timedelta
        
        checkin_time = datetime.strptime(checkin_date, "%Y-%m-%d")
        if is_duplicate:
            checkin_time += timedelta(hours=2)
        
        checkin_response = client.post(
            "/api/v1/checkin/",
            json={
                "user_id": user_id,
                "geofence_id": geofence_id,
                "latitude": 39.9042 if is_in_fence else 39.9100,
                "longitude": 116.4074 if is_in_fence else 116.4200,
                "checkin_time": checkin_time.isoformat(),
                "device_id": "test-device-advanced"
            }
        )
        return checkin_response

    def test_advanced_history_basic_query(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "advanceduser1", "name": "Advanced User 1"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Advanced Office 1",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        self.create_test_data(client, user_id, geofence_id, "2026-04-28")
        self.create_test_data(client, user_id, geofence_id, "2026-04-29")
        
        history_response = client.get(
            f"/api/v1/checkin/history/{user_id}"
        )
        
        assert history_response.status_code == 200
        data = history_response.json()
        
        assert "records" in data
        assert "summary" in data
        assert "pagination" in data
        assert len(data["records"]) >= 2
        assert data["summary"]["total_records"] >= 2
        assert data["pagination"]["total"] >= 2

    def test_advanced_history_filter_by_geofence_id(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "advanceduser2", "name": "Advanced User 2"}
        )
        user_id = user_response.json()["id"]
        
        geofence1_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Geofence A",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence1_id = geofence1_response.json()["id"]
        
        geofence2_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Geofence B",
                "latitude": 40.0000,
                "longitude": 116.5000,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence2_id = geofence2_response.json()["id"]
        
        self.create_test_data(client, user_id, geofence1_id, "2026-04-28")
        self.create_test_data(client, user_id, geofence1_id, "2026-04-29")
        self.create_test_data(client, user_id, geofence2_id, "2026-04-29")
        
        history_response = client.get(
            f"/api/v1/checkin/history/{user_id}?geofence_id={geofence1_id}"
        )
        
        assert history_response.status_code == 200
        data = history_response.json()
        
        assert len(data["records"]) >= 2
        for record in data["records"]:
            assert record["geofence_id"] == geofence1_id

    def test_advanced_history_filter_by_date_range(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "advanceduser3", "name": "Advanced User 3"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Date Range Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        self.create_test_data(client, user_id, geofence_id, "2026-04-25")
        self.create_test_data(client, user_id, geofence_id, "2026-04-26")
        self.create_test_data(client, user_id, geofence_id, "2026-04-27")
        self.create_test_data(client, user_id, geofence_id, "2026-04-28")
        
        history_response = client.get(
            f"/api/v1/checkin/history/{user_id}?start_date=2026-04-26&end_date=2026-04-27"
        )
        
        assert history_response.status_code == 200
        data = history_response.json()
        
        assert len(data["records"]) == 2
        assert data["summary"]["total_records"] == 2

    def test_advanced_history_filter_by_exception(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "advanceduser4", "name": "Advanced User 4"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Exception Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 100.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        self.create_test_data(client, user_id, geofence_id, "2026-04-28", is_in_fence=True)
        self.create_test_data(client, user_id, geofence_id, "2026-04-29", is_in_fence=False)
        
        history_response = client.get(
            f"/api/v1/checkin/history/{user_id}?has_exception=true"
        )
        
        assert history_response.status_code == 200
        data = history_response.json()
        
        for record in data["records"]:
            assert record["has_exception"] is True
        
        assert data["summary"]["exception_count"] == len(data["records"])

    def test_advanced_history_filter_by_duplicate(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "advanceduser5", "name": "Advanced User 5"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Duplicate Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        self.create_test_data(client, user_id, geofence_id, "2026-04-28", is_duplicate=False)
        self.create_test_data(client, user_id, geofence_id, "2026-04-28", is_duplicate=True)
        
        history_response = client.get(
            f"/api/v1/checkin/history/{user_id}?is_duplicate=true"
        )
        
        assert history_response.status_code == 200
        data = history_response.json()
        
        for record in data["records"]:
            assert record["is_duplicate"] is True
        
        assert data["summary"]["duplicate_count"] == len(data["records"])

    def test_advanced_history_combined_filters(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "advanceduser6", "name": "Advanced User 6"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Combined Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        self.create_test_data(client, user_id, geofence_id, "2026-04-28", is_duplicate=False)
        self.create_test_data(client, user_id, geofence_id, "2026-04-28", is_duplicate=True)
        self.create_test_data(client, user_id, geofence_id, "2026-04-29", is_duplicate=True)
        
        history_response = client.get(
            f"/api/v1/checkin/history/{user_id}?geofence_id={geofence_id}&start_date=2026-04-28&end_date=2026-04-28&is_duplicate=true"
        )
        
        assert history_response.status_code == 200
        data = history_response.json()
        
        for record in data["records"]:
            assert record["geofence_id"] == geofence_id
            assert record["is_duplicate"] is True

    def test_advanced_history_pagination(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "advanceduser7", "name": "Advanced User 7"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Pagination Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        from datetime import datetime, timedelta
        for i in range(5):
            checkin_time = datetime.now() - timedelta(days=i)
            client.post(
                "/api/v1/checkin/",
                json={
                    "user_id": user_id,
                    "geofence_id": geofence_id,
                    "latitude": 39.9042,
                    "longitude": 116.4074,
                    "checkin_time": checkin_time.isoformat(),
                    "device_id": f"test-device-pagination-{i}"
                }
            )
        
        page1_response = client.get(
            f"/api/v1/checkin/history/{user_id}?skip=0&limit=2"
        )
        assert page1_response.status_code == 200
        page1_data = page1_response.json()
        
        assert len(page1_data["records"]) == 2
        assert page1_data["pagination"]["skip"] == 0
        assert page1_data["pagination"]["limit"] == 2
        assert page1_data["pagination"]["total"] >= 5
        
        page2_response = client.get(
            f"/api/v1/checkin/history/{user_id}?skip=2&limit=2"
        )
        assert page2_response.status_code == 200
        page2_data = page2_response.json()
        
        assert len(page2_data["records"]) == 2
        assert page2_data["pagination"]["skip"] == 2
        
        page1_ids = [r["id"] for r in page1_data["records"]]
        page2_ids = [r["id"] for r in page2_data["records"]]
        assert len(set(page1_ids) & set(page2_ids)) == 0

    def test_advanced_history_summary_stats(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "advanceduser8", "name": "Advanced User 8"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Summary Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 100.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        self.create_test_data(client, user_id, geofence_id, "2026-04-28", is_in_fence=True)
        self.create_test_data(client, user_id, geofence_id, "2026-04-28", is_in_fence=True, is_duplicate=True)
        self.create_test_data(client, user_id, geofence_id, "2026-04-29", is_in_fence=False)
        
        history_response = client.get(
            f"/api/v1/checkin/history/{user_id}"
        )
        
        assert history_response.status_code == 200
        data = history_response.json()
        summary = data["summary"]
        
        assert summary["total_records"] >= 3
        assert summary["in_fence_count"] >= 2
        assert summary["exception_count"] >= 1
        assert summary["duplicate_count"] >= 1

    def test_advanced_history_user_not_found(self, client):
        history_response = client.get(
            "/api/v1/checkin/history/999999"
        )
        
        assert history_response.status_code == 404
        assert "User not found" in history_response.json()["detail"]

    def test_advanced_history_empty_result_stability(self, client):
        user_response = client.post(
            "/api/v1/users/",
            json={"username": "emptyuser", "name": "Empty User"}
        )
        user_id = user_response.json()["id"]
        
        geofence_response = client.post(
            "/api/v1/geofences/",
            json={
                "name": "Empty Office",
                "latitude": 39.9042,
                "longitude": 116.4074,
                "radius": 500.0,
                "is_active": True,
                "fence_type": "circle"
            }
        )
        geofence_id = geofence_response.json()["id"]
        
        self.create_test_data(client, user_id, geofence_id, "2026-04-28")
        
        history_response = client.get(
            f"/api/v1/checkin/history/{user_id}?start_date=2025-01-01&end_date=2025-12-31"
        )
        
        assert history_response.status_code == 200
        data = history_response.json()
        
        assert "records" in data
        assert "summary" in data
        assert "pagination" in data
        
        assert data["records"] == []
        
        assert data["summary"]["total_records"] == 0
        assert data["summary"]["exception_count"] == 0
        assert data["summary"]["in_fence_count"] == 0
        assert data["summary"]["duplicate_count"] == 0
        
        assert data["pagination"]["skip"] == 0
        assert data["pagination"]["limit"] == 100
        assert data["pagination"]["total"] == 0
