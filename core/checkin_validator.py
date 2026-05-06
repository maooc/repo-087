from datetime import datetime
from typing import Optional, Tuple, List, Dict, Any
from abc import ABC, abstractmethod

from models import GeoFence, CheckinRecord
from core.distance import DistanceCalculator


class BaseCheckinValidator(ABC):
    @abstractmethod
    def validate_position(
        self,
        point_lat: float,
        point_lon: float,
        geofence: GeoFence
    ) -> Tuple[bool, float]:
        pass

    @abstractmethod
    def is_duplicate_checkin(
        self,
        user_id: int,
        geofence_id: int,
        checkin_date: str,
        existing_records: List[CheckinRecord]
    ) -> bool:
        pass

    @abstractmethod
    def should_generate_exception(
        self,
        is_in_fence: bool,
        is_duplicate: bool
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        pass


class CircleCheckinValidator(BaseCheckinValidator):
    def __init__(self, distance_calculator: Optional[DistanceCalculator] = None):
        self.distance_calculator = distance_calculator or DistanceCalculator()

    def validate_position(
        self,
        point_lat: float,
        point_lon: float,
        geofence: GeoFence
    ) -> Tuple[bool, float]:
        if geofence.fence_type == "circle":
            return self.distance_calculator.is_point_in_circle(
                point_lat, point_lon,
                geofence.latitude, geofence.longitude,
                geofence.radius
            )
        return False, 0.0

    def is_duplicate_checkin(
        self,
        user_id: int,
        geofence_id: int,
        checkin_date: str,
        existing_records: List[CheckinRecord]
    ) -> bool:
        for record in existing_records:
            if (record.user_id == user_id and 
                record.geofence_id == geofence_id and 
                record.checkin_date == checkin_date and
                not record.is_duplicate):
                return True
        return False

    def should_generate_exception(
        self,
        is_in_fence: bool,
        is_duplicate: bool
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        if is_duplicate:
            return True, "duplicate_checkin", "User has already checked in today for this geofence"
        elif not is_in_fence:
            return True, "out_of_fence", "Checkin location is outside the geofence boundary"
        return False, None, None


class PolygonCheckinValidator(BaseCheckinValidator):
    def __init__(self, distance_calculator: Optional[DistanceCalculator] = None):
        self.distance_calculator = distance_calculator or DistanceCalculator()

    def validate_position(
        self,
        point_lat: float,
        point_lon: float,
        geofence: GeoFence
    ) -> Tuple[bool, float]:
        if geofence.fence_type == "polygon":
            is_inside = self.distance_calculator.is_point_in_polygon(
                point_lat, point_lon,
                [(geofence.latitude, geofence.longitude)]
            )
            distance = self.distance_calculator.calculate(
                point_lat, point_lon,
                geofence.latitude, geofence.longitude
            )
            return is_inside, distance
        return False, 0.0

    def is_duplicate_checkin(
        self,
        user_id: int,
        geofence_id: int,
        checkin_date: str,
        existing_records: List[CheckinRecord]
    ) -> bool:
        for record in existing_records:
            if (record.user_id == user_id and 
                record.geofence_id == geofence_id and 
                record.checkin_date == checkin_date and
                not record.is_duplicate):
                return True
        return False

    def should_generate_exception(
        self,
        is_in_fence: bool,
        is_duplicate: bool
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        if is_duplicate:
            return True, "duplicate_checkin", "User has already checked in today for this geofence"
        elif not is_in_fence:
            return True, "out_of_fence", "Checkin location is outside the geofence boundary"
        return False, None, None


class CheckinValidator:
    _validators: Dict[str, BaseCheckinValidator]

    def __init__(self):
        self._validators = {
            "circle": CircleCheckinValidator(),
            "polygon": PolygonCheckinValidator()
        }

    def _get_validator(self, fence_type: str) -> BaseCheckinValidator:
        return self._validators.get(fence_type, self._validators["circle"])

    def validate_position(
        self,
        point_lat: float,
        point_lon: float,
        geofence: GeoFence
    ) -> Tuple[bool, float]:
        validator = self._get_validator(geofence.fence_type)
        return validator.validate_position(point_lat, point_lon, geofence)

    def is_duplicate_checkin(
        self,
        user_id: int,
        geofence_id: int,
        checkin_date: str,
        existing_records: List[CheckinRecord]
    ) -> bool:
        validator = self._validators["circle"]
        return validator.is_duplicate_checkin(
            user_id, geofence_id, checkin_date, existing_records
        )

    def should_generate_exception(
        self,
        is_in_fence: bool,
        is_duplicate: bool
    ) -> Tuple[bool, Optional[str], Optional[str]]:
        validator = self._validators["circle"]
        return validator.should_generate_exception(is_in_fence, is_duplicate)
