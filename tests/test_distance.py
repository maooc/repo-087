import pytest
from core.distance import DistanceCalculator, HaversineDistanceCalculator


class TestDistanceCalculator:
    @pytest.fixture
    def calculator(self):
        return DistanceCalculator()

    def test_calculate_distance_between_same_point(self, calculator):
        lat, lon = 39.9042, 116.4074
        distance = calculator.calculate(lat, lon, lat, lon)
        assert distance == pytest.approx(0.0, abs=0.1)

    def test_calculate_distance_known_points(self, calculator):
        beijing_lat, beijing_lon = 39.9042, 116.4074
        shanghai_lat, shanghai_lon = 31.2304, 121.4737
        
        distance = calculator.calculate(
            beijing_lat, beijing_lon,
            shanghai_lat, shanghai_lon
        )
        
        assert distance > 1000000
        assert distance < 1500000

    def test_is_point_in_circle_inside(self, calculator):
        center_lat, center_lon = 39.9042, 116.4074
        radius = 500.0
        
        point_lat = 39.9042
        point_lon = 116.4074
        
        is_inside, distance = calculator.is_point_in_circle(
            point_lat, point_lon,
            center_lat, center_lon,
            radius
        )
        
        assert is_inside is True
        assert distance < radius

    def test_is_point_in_circle_outside(self, calculator):
        center_lat, center_lon = 39.9042, 116.4074
        radius = 500.0
        
        point_lat = 39.9100
        point_lon = 116.4200
        
        is_inside, distance = calculator.is_point_in_circle(
            point_lat, point_lon,
            center_lat, center_lon,
            radius
        )
        
        assert is_inside is False
        assert distance > radius

    def test_is_point_in_circle_on_boundary(self, calculator):
        center_lat, center_lon = 39.9042, 116.4074
        radius = 100.0
        
        approx_lat = 39.9042 + 0.0009
        approx_lon = 116.4074
        
        is_inside, distance = calculator.is_point_in_circle(
            approx_lat, approx_lon,
            center_lat, center_lon,
            radius
        )
        
        assert distance == pytest.approx(100.0, abs=10.0)


class TestHaversineDistanceCalculator:
    @pytest.fixture
    def calculator(self):
        return HaversineDistanceCalculator()

    def test_earth_radius_constant(self, calculator):
        assert calculator.EARTH_RADIUS_KM == 6371.0

    def test_calculate_returns_meters(self, calculator):
        lat1, lon1 = 39.9042, 116.4074
        lat2, lon2 = 39.9043, 116.4075
        
        distance = calculator.calculate(lat1, lon1, lat2, lon2)
        
        assert isinstance(distance, float)
        assert distance > 0

    def test_singleton_behavior(self):
        calc1 = DistanceCalculator()
        calc2 = DistanceCalculator()
        
        assert calc1 is calc2
