from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database import engine, Base
from routers import geofence, checkin, user, audit

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(geofence.router, prefix=settings.API_V1_STR, tags=["geofence"])
app.include_router(checkin.router, prefix=settings.API_V1_STR, tags=["checkin"])
app.include_router(user.router, prefix=settings.API_V1_STR, tags=["user"])
app.include_router(audit.router, prefix=settings.API_V1_STR, tags=["audit"])


@app.get("/")
def read_root():
    return {"message": "GeoFence Checkin Service is running"}
