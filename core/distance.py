import math
from abc import ABC, abstractmethod
from typing import List, Tuple, Optional


class BaseDistanceCalculator(ABC):
    @abstractmethod
    def calculate(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        pass

    @abstractmethod
    def is_point_in_circle(
        self, 
        point_lat: float, 
        point_lon: float, 
        center_lat: float, 
        center_lon: float, 
        radius: float
    ) -> Tuple[bool, float]:
        pass

    @abstractmethod
    def is_point_in_polygon(
        self,
        point_lat: float,
        point_lon: float,
        polygon_points: List[Tuple[float, float]]
    ) -> bool:
        pass


class HaversineDistanceCalculator(BaseDistanceCalculator):
    EARTH_RADIUS_KM = 6371.0

    def calculate(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        lat1_rad = math.radians(lat1)
        lon1_rad = math.radians(lon1)
        lat2_rad = math.radians(lat2)
        lon2_rad = math.radians(lon2)

        dlat = lat2_rad - lat1_rad
        dlon = lon2_rad - lon1_rad

        a = math.sin(dlat / 2) ** 2 + \
            math.cos(lat1_rad) * math.cos(lat2_rad) * \
            math.sin(dlon / 2) ** 2
        
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        distance_km = self.EARTH_RADIUS_KM * c
        distance_m = distance_km * 1000
        
        return distance_m

    def is_point_in_circle(
        self, 
        point_lat: float, 
        point_lon: float, 
        center_lat: float, 
        center_lon: float, 
        radius: float
    ) -> Tuple[bool, float]:
        distance = self.calculate(point_lat, point_lon, center_lat, center_lon)
        is_inside = distance <= radius
        return is_inside, distance

    def is_point_in_polygon(
        self,
        point_lat: float,
        point_lon: float,
        polygon_points: List[Tuple[float, float]]
    ) -> bool:
        n = len(polygon_points)
        inside = False
        
        p1_lat, p1_lon = polygon_points[0]
        
        for i in range(n + 1):
            p2_lat, p2_lon = polygon_points[i % n]
            
            if point_lat > min(p1_lat, p2_lat):
                if point_lat <= max(p1_lat, p2_lat):
                    if point_lon <= max(p1_lon, p2_lon):
                        if p1_lat != p2_lat:
                            xinters = (point_lat - p1_lat) * (p2_lon - p1_lon) / (p2_lat - p1_lat) + p1_lon
                        else:
                            xinters = p1_lon
                        
                        if p1_lon == p2_lon or point_lon <= xinters:
                            inside = not inside
            
            p1_lat, p1_lon = p2_lat, p2_lon
        
        return inside


class DistanceCalculator:
    _instance: Optional['DistanceCalculator'] = None
    _calculator: BaseDistanceCalculator

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._calculator = HaversineDistanceCalculator()
        return cls._instance

    def calculate(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        return self._calculator.calculate(lat1, lon1, lat2, lon2)

    def is_point_in_circle(
        self, 
        point_lat: float, 
        point_lon: float, 
        center_lat: float, 
        center_lon: float, 
        radius: float
    ) -> Tuple[bool, float]:
        return self._calculator.is_point_in_circle(
            point_lat, point_lon, center_lat, center_lon, radius
        )

    def is_point_in_polygon(
        self,
        point_lat: float,
        point_lon: float,
        polygon_points: List[Tuple[float, float]]
    ) -> bool:
        return self._calculator.is_point_in_polygon(
            point_lat, point_lon, polygon_points
        )
