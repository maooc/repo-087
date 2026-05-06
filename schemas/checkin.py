from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class CheckinRequest(BaseModel):
    user_id: int = Field(..., gt=0)
    geofence_id: int = Field(..., gt=0)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    checkin_time: datetime = Field(default_factory=datetime.utcnow)
    device_id: Optional[str] = Field(None, max_length=100)


class CheckinResponse(BaseModel):
    id: int
    user_id: int
    geofence_id: Optional[int]
    latitude: float
    longitude: float
    checkin_time: datetime
    device_id: Optional[str]
    distance_to_center: Optional[float]
    is_in_fence: bool
    is_duplicate: bool
    created_at: datetime

    class Config:
        from_attributes = True


class CheckinHistoryResponse(BaseModel):
    id: int
    user_id: int
    geofence_id: Optional[int]
    geofence_name: Optional[str]
    latitude: float
    longitude: float
    checkin_time: datetime
    device_id: Optional[str]
    distance_to_center: Optional[float]
    is_in_fence: bool
    is_duplicate: bool
    has_exception: bool

    class Config:
        from_attributes = True


class CheckinHistoryQueryParams(BaseModel):
    geofence_id: Optional[int] = Field(None, description="按地理围栏ID筛选")
    start_date: Optional[str] = Field(None, description="开始日期 (格式: YYYY-MM-DD)")
    end_date: Optional[str] = Field(None, description="结束日期 (格式: YYYY-MM-DD)")
    has_exception: Optional[bool] = Field(None, description="按是否有异常筛选")
    is_duplicate: Optional[bool] = Field(None, description="按是否重复签到筛选")
    skip: int = Field(0, ge=0, description="跳过的记录数")
    limit: int = Field(100, ge=1, le=1000, description="返回的最大记录数")


class CheckinHistorySummary(BaseModel):
    total_records: int = Field(..., description="总记录数")
    exception_count: int = Field(..., description="异常记录数")
    in_fence_count: int = Field(..., description="围栏内签到数")
    duplicate_count: int = Field(..., description="重复签到数")


class PaginationInfo(BaseModel):
    skip: int = Field(..., description="跳过的记录数")
    limit: int = Field(..., description="每页记录数")
    total: int = Field(..., description="总记录数")


class CheckinHistoryListResponse(BaseModel):
    records: List[CheckinHistoryResponse] = Field(..., description="签到记录列表")
    summary: CheckinHistorySummary = Field(..., description="汇总统计信息")
    pagination: PaginationInfo = Field(..., description="分页信息")
