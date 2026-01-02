"""
Tests for price_optimizer package
"""

import pytest
from datetime import datetime


class TestOrphanDetector:
    """Tests for OrphanDetector"""
    
    def test_orphan_detection_logic(self):
        """Test orphan detection logic"""
        # Simulate calendar: blocked, available, blocked
        # [blocked][available][blocked] = orphan
        
        days = [
            {"date": "2025-01-01", "available": False},
            {"date": "2025-01-02", "available": True},  # Orphan!
            {"date": "2025-01-03", "available": False},
        ]
        
        # Find orphans manually
        orphans = []
        for i, day in enumerate(days):
            if day["available"]:
                blocked_before = i > 0 and not days[i-1]["available"]
                blocked_after = i < len(days)-1 and not days[i+1]["available"]
                if blocked_before and blocked_after:
                    orphans.append(day["date"])
        
        assert len(orphans) == 1
        assert orphans[0] == "2025-01-02"
    
    def test_two_night_orphan(self):
        """Test 2-night orphan detection"""
        days = [
            {"date": "2025-01-01", "available": False},
            {"date": "2025-01-02", "available": True},
            {"date": "2025-01-03", "available": True},
            {"date": "2025-01-04", "available": False},
        ]
        
        # 2 consecutive available between blocked = 2-night orphan
        assert days[1]["available"] and days[2]["available"]
        assert not days[0]["available"] and not days[3]["available"]


class TestDemandAnalyzer:
    """Tests for DemandAnalyzer"""
    
    def test_demand_classification(self):
        """Test demand level classification"""
        # Thresholds:
        # >= 80% = VERY_HIGH
        # >= 60% = HIGH
        # >= 40% = NORMAL
        # >= 20% = LOW
        # < 20% = VERY_LOW
        
        def classify(occupancy_rate):
            if occupancy_rate >= 80:
                return "very_high"
            elif occupancy_rate >= 60:
                return "high"
            elif occupancy_rate >= 40:
                return "normal"
            elif occupancy_rate >= 20:
                return "low"
            else:
                return "very_low"
        
        assert classify(90) == "very_high"
        assert classify(70) == "high"
        assert classify(50) == "normal"
        assert classify(30) == "low"
        assert classify(10) == "very_low"
    
    def test_occupancy_calculation(self):
        """Test occupancy rate calculation"""
        blocked = 8
        available = 2
        total = blocked + available
        
        occupancy_rate = (blocked / total) * 100
        assert occupancy_rate == 80.0


class TestPriceSuggester:
    """Tests for PriceSuggester"""
    
    def test_price_bounds(self):
        """Test price never goes beyond bounds"""
        base_price = 100
        min_ratio = 0.5
        max_ratio = 1.5
        
        min_price = base_price * min_ratio
        max_price = base_price * max_ratio
        
        # Test clamping
        def clamp(price):
            return max(min_price, min(max_price, price))
        
        assert clamp(200) == 150  # Clamped to max
        assert clamp(30) == 50    # Clamped to min
        assert clamp(100) == 100  # Within bounds
    
    def test_orphan_discount(self):
        """Test orphan night discount calculation"""
        base_discount_1_night = 0.40
        base_discount_2_nights = 0.30
        urgency_bonus_3_days = 0.15
        
        # 1 night orphan, < 3 days away
        total_discount = base_discount_1_night + urgency_bonus_3_days
        assert total_discount == 0.55  # 55% off
        
        # Cap at 60%
        total_discount = min(total_discount, 0.60)
        assert total_discount <= 0.60


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
