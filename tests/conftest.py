import pytest
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from database import Base, get_db
from main import app
from models import (
    User, GeoFence, CheckinRecord, CheckinException,
    BatchCheckin, BatchCheckinItem
)

TEST_DATABASE_URL = "sqlite:///./test_geofence.db"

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


@pytest.fixture
def test_user(db_session):
    user = User(
        username="testuser",
        name="Test User"
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def test_geofence(db_session):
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
