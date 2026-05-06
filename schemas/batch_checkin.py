from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class BatchCheckinItemRequest(BaseModel):
    user_id: int = Field(..., gt=0)
    geofence_id: int = Field(..., gt=0)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    checkin_time: datetime = Field(default_factory=datetime.utcnow)
    device_id: Optional[str] = Field(None, max_length=100)


class BatchCheckinRequest(BaseModel):
    batch_number: Optional[str] = Field(None, max_length=100, description="批次号，用于幂等去重")
    items: List[BatchCheckinItemRequest] = Field(..., min_length=1, description="签到记录列表")


class BatchCheckinItemResult(BaseModel):
    index: int = Field(..., description="在请求中的索引位置")
    success: bool = Field(..., description="是否处理成功")
    error_reason: Optional[str] = Field(None, description="失败原因")
    record_id: Optional[int] = Field(None, description="签到记录ID")
    is_in_fence: Optional[bool] = Field(None, description="是否在围栏内")
    is_duplicate: Optional[bool] = Field(None, description="是否重复签到")
    has_exception: Optional[bool] = Field(None, description="是否生成异常")
    
    user_id: Optional[int] = Field(None, description="用户ID")
    geofence_id: Optional[int] = Field(None, description="围栏ID")


class BatchCheckinSummary(BaseModel):
    total_count: int = Field(..., description="总记录数")
    success_count: int = Field(..., description="成功数")
    failure_count: int = Field(..., description="失败数")
    exception_count: int = Field(..., description="异常数")


class BatchCheckinResponse(BaseModel):
    batch_id: int = Field(..., description="批次ID")
    batch_number: Optional[str] = Field(None, description="批次号")
    status: str = Field(..., description="处理状态")
    is_idempotent: bool = Field(..., description="是否为幂等返回（即之前已处理过）")
    
    summary: BatchCheckinSummary = Field(..., description="汇总统计")
    results: List[BatchCheckinItemResult] = Field(..., description="每条记录的处理结果")


class BatchCheckinStatusResponse(BaseModel):
    batch_id: int = Field(..., description="批次ID")
    batch_number: Optional[str] = Field(None, description="批次号")
    status: str = Field(..., description="处理状态")
    
    summary: BatchCheckinSummary = Field(..., description="汇总统计")
    created_at: datetime = Field(..., description="创建时间")
    completed_at: Optional[datetime] = Field(None, description="完成时间")
