"""
Demand Analyzer
===============

Analyzes demand based on competitor availability.

Logic:
- If 80%+ competitors are booked → HIGH DEMAND → Increase price
- If 50-80% booked → NORMAL DEMAND → Keep price stable  
- If <50% booked → LOW DEMAND → Decrease price
"""

from dataclasses import dataclass, asdict
from datetime import datetime
from enum import Enum
from typing import List, Dict, Optional

from airbnb_scraper import ListingCalendar


class DemandLevel(Enum):
    """Demand level classification."""
    VERY_HIGH = "very_high"  # 80%+ blocked
    HIGH = "high"            # 60-80% blocked
    NORMAL = "normal"        # 40-60% blocked
    LOW = "low"              # 20-40% blocked
    VERY_LOW = "very_low"    # <20% blocked


@dataclass
class DemandAnalysis:
    """Demand analysis for a specific date."""
    date: str
    
    # Raw numbers
    total_competitors: int
    blocked_count: int
    available_count: int
    
    # Percentages
    occupancy_rate: float  # % of competitors blocked
    availability_rate: float  # % of competitors available
    
    # Demand classification
    demand_level: DemandLevel
    demand_score: float  # 0-100
    
    # Competitor pricing
    competitor_prices: List[float]
    avg_competitor_price: float
    min_competitor_price: float
    max_competitor_price: float
    median_competitor_price: float
    
    # Recommendation
    price_adjustment: float  # e.g., 0.15 = +15%, -0.10 = -10%
    
    def to_dict(self) -> dict:
        d = asdict(self)
        d["demand_level"] = self.demand_level.value
        return d


class DemandAnalyzer:
    """
    Analyzes demand based on competitor availability.
    
    Example:
        analyzer = DemandAnalyzer()
        
        # Analyze a single date
        analysis = analyzer.analyze_date(competitor_calendars, "2025-02-14")
        print(f"Demand: {analysis.demand_level.value}")
        print(f"Suggested adjustment: {analysis.price_adjustment:+.0%}")
        
        # Analyze a range
        analyses = analyzer.analyze_range(competitor_calendars, "2025-02-01", "2025-02-28")
    """
    
    # Price adjustment by demand level
    ADJUSTMENTS = {
        DemandLevel.VERY_HIGH: 0.25,   # +25%
        DemandLevel.HIGH: 0.15,        # +15%
        DemandLevel.NORMAL: 0.0,       # No change
        DemandLevel.LOW: -0.10,        # -10%
        DemandLevel.VERY_LOW: -0.20,   # -20%
    }
    
    # Thresholds for demand classification (occupancy rate)
    THRESHOLDS = {
        DemandLevel.VERY_HIGH: 80,
        DemandLevel.HIGH: 60,
        DemandLevel.NORMAL: 40,
        DemandLevel.LOW: 20,
        DemandLevel.VERY_LOW: 0,
    }
    
    def analyze_date(
        self,
        competitor_calendars: List[ListingCalendar],
        target_date: str,
    ) -> DemandAnalysis:
        """
        Analyze demand for a specific date.
        
        Args:
            competitor_calendars: List of competitor calendars
            target_date: Date to analyze (YYYY-MM-DD)
            
        Returns:
            DemandAnalysis with demand metrics and price recommendation
        """
        total = len(competitor_calendars)
        if total == 0:
            return self._empty_analysis(target_date)
        
        blocked_count = 0
        available_count = 0
        prices = []
        
        for cal in competitor_calendars:
            # Find the day in this calendar
            day = next((d for d in cal.days if d.date == target_date), None)
            if not day:
                continue
            
            if day.available:
                available_count += 1
                if day.price > 0:
                    prices.append(day.price)
            else:
                blocked_count += 1
        
        # Calculate rates
        counted = blocked_count + available_count
        if counted == 0:
            return self._empty_analysis(target_date)
        
        occupancy_rate = (blocked_count / counted) * 100
        availability_rate = (available_count / counted) * 100
        
        # Classify demand
        demand_level = self._classify_demand(occupancy_rate)
        demand_score = occupancy_rate  # 0-100
        
        # Price statistics
        avg_price = sum(prices) / len(prices) if prices else 0
        min_price = min(prices) if prices else 0
        max_price = max(prices) if prices else 0
        median_price = sorted(prices)[len(prices)//2] if prices else 0
        
        # Get recommended adjustment
        price_adjustment = self.ADJUSTMENTS[demand_level]
        
        return DemandAnalysis(
            date=target_date,
            total_competitors=total,
            blocked_count=blocked_count,
            available_count=available_count,
            occupancy_rate=round(occupancy_rate, 1),
            availability_rate=round(availability_rate, 1),
            demand_level=demand_level,
            demand_score=round(demand_score, 1),
            competitor_prices=prices,
            avg_competitor_price=round(avg_price, 2),
            min_competitor_price=min_price,
            max_competitor_price=max_price,
            median_competitor_price=median_price,
            price_adjustment=price_adjustment,
        )
    
    def analyze_range(
        self,
        competitor_calendars: List[ListingCalendar],
        start_date: str,
        end_date: str,
    ) -> List[DemandAnalysis]:
        """
        Analyze demand for a date range.
        
        Args:
            competitor_calendars: List of competitor calendars
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            
        Returns:
            List of DemandAnalysis, one per date
        """
        # Collect all unique dates in range from any calendar
        all_dates = set()
        for cal in competitor_calendars:
            for day in cal.days:
                if start_date <= day.date <= end_date:
                    all_dates.add(day.date)
        
        analyses = []
        for date in sorted(all_dates):
            analysis = self.analyze_date(competitor_calendars, date)
            analyses.append(analysis)
        
        return analyses
    
    def _classify_demand(self, occupancy_rate: float) -> DemandLevel:
        """Classify demand level based on occupancy rate."""
        if occupancy_rate >= self.THRESHOLDS[DemandLevel.VERY_HIGH]:
            return DemandLevel.VERY_HIGH
        elif occupancy_rate >= self.THRESHOLDS[DemandLevel.HIGH]:
            return DemandLevel.HIGH
        elif occupancy_rate >= self.THRESHOLDS[DemandLevel.NORMAL]:
            return DemandLevel.NORMAL
        elif occupancy_rate >= self.THRESHOLDS[DemandLevel.LOW]:
            return DemandLevel.LOW
        else:
            return DemandLevel.VERY_LOW
    
    def _empty_analysis(self, date: str) -> DemandAnalysis:
        """Return empty analysis when no data available."""
        return DemandAnalysis(
            date=date,
            total_competitors=0,
            blocked_count=0,
            available_count=0,
            occupancy_rate=0,
            availability_rate=0,
            demand_level=DemandLevel.NORMAL,
            demand_score=50,
            competitor_prices=[],
            avg_competitor_price=0,
            min_competitor_price=0,
            max_competitor_price=0,
            median_competitor_price=0,
            price_adjustment=0,
        )
    
    def summarize(self, analyses: List[DemandAnalysis]) -> dict:
        """Summarize demand analyses."""
        if not analyses:
            return {"total_dates": 0}
        
        return {
            "total_dates": len(analyses),
            "very_high_demand_days": sum(1 for a in analyses if a.demand_level == DemandLevel.VERY_HIGH),
            "high_demand_days": sum(1 for a in analyses if a.demand_level == DemandLevel.HIGH),
            "normal_demand_days": sum(1 for a in analyses if a.demand_level == DemandLevel.NORMAL),
            "low_demand_days": sum(1 for a in analyses if a.demand_level == DemandLevel.LOW),
            "very_low_demand_days": sum(1 for a in analyses if a.demand_level == DemandLevel.VERY_LOW),
            "avg_demand_score": round(sum(a.demand_score for a in analyses) / len(analyses), 1),
            "avg_competitor_price": round(sum(a.avg_competitor_price for a in analyses if a.avg_competitor_price > 0) / max(1, sum(1 for a in analyses if a.avg_competitor_price > 0)), 2),
        }
