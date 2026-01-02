"""
Price Suggester
===============

Generates optimal price suggestions based on:
- Demand analysis (competitor availability)
- Orphan night status
- Your base price
- Competitor prices
- Days until date
"""

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import List, Optional

from .demand import DemandAnalysis, DemandLevel
from .orphans import OrphanNight


@dataclass
class PriceSuggestion:
    """Price suggestion for a specific date."""
    date: str
    
    # Current state
    current_price: float
    is_available: bool
    
    # Analysis
    demand_level: str
    demand_score: float
    is_orphan: bool
    days_until: int
    
    # Competitor context
    avg_competitor_price: float
    min_competitor_price: float
    max_competitor_price: float
    
    # Suggestion
    suggested_price: float
    adjustment_percent: float  # e.g., 15.0 = +15%, -20.0 = -20%
    confidence: str  # high, medium, low
    reason: str
    
    # Priority
    priority: str  # critical, high, medium, low
    
    def to_dict(self) -> dict:
        return asdict(self)


class PriceSuggester:
    """
    Generates price suggestions combining demand and orphan analysis.
    
    Example:
        suggester = PriceSuggester(base_price=100)
        
        suggestion = suggester.suggest(
            date="2025-02-14",
            current_price=100,
            is_available=True,
            demand_analysis=demand,
            orphan_info=orphan,  # Optional
        )
        
        print(f"Suggest: €{suggestion.suggested_price} ({suggestion.reason})")
    """
    
    def __init__(
        self,
        base_price: float = 100,
        min_price_ratio: float = 0.50,  # Never go below 50% of base
        max_price_ratio: float = 1.50,  # Never go above 150% of base
        competitor_weight: float = 0.3,  # How much to weight competitor prices
    ):
        self.base_price = base_price
        self.min_price_ratio = min_price_ratio
        self.max_price_ratio = max_price_ratio
        self.competitor_weight = competitor_weight
        
        # Absolute bounds
        self.min_price = base_price * min_price_ratio
        self.max_price = base_price * max_price_ratio
    
    def suggest(
        self,
        date: str,
        current_price: float,
        is_available: bool,
        demand_analysis: DemandAnalysis,
        orphan_info: Optional[OrphanNight] = None,
        days_until: Optional[int] = None,
    ) -> PriceSuggestion:
        """
        Generate price suggestion for a date.
        
        Args:
            date: Target date
            current_price: Your current price
            is_available: Whether the date is available
            demand_analysis: Demand analysis for this date
            orphan_info: OrphanNight if this is an orphan date
            days_until: Days until this date (for urgency)
            
        Returns:
            PriceSuggestion with recommended price
        """
        if days_until is None:
            today = datetime.now()
            target = datetime.strptime(date, "%Y-%m-%d")
            days_until = max(0, (target - today).days)
        
        # Start with current price
        base = current_price if current_price > 0 else self.base_price
        
        # Priority 1: Orphan nights get aggressive discounts
        if orphan_info and date in orphan_info.dates:
            return self._suggest_orphan_price(
                date, base, orphan_info, demand_analysis, days_until
            )
        
        # Priority 2: Demand-based pricing
        return self._suggest_demand_price(
            date, base, is_available, demand_analysis, days_until
        )
    
    def _suggest_orphan_price(
        self,
        date: str,
        base: float,
        orphan: OrphanNight,
        demand: DemandAnalysis,
        days_until: int,
    ) -> PriceSuggestion:
        """Generate price for orphan night."""
        # Use the orphan's suggested price/discount
        suggested = orphan.suggested_price
        discount = orphan.suggested_discount
        
        # But also consider competitor prices as a floor
        if demand.min_competitor_price > 0:
            floor = demand.min_competitor_price * 0.7  # 30% below min competitor
            suggested = max(suggested, floor)
        
        # Ensure within bounds
        suggested = self._clamp_price(suggested)
        
        adjustment = ((suggested / base) - 1) * 100
        
        return PriceSuggestion(
            date=date,
            current_price=base,
            is_available=True,
            demand_level=demand.demand_level.value,
            demand_score=demand.demand_score,
            is_orphan=True,
            days_until=days_until,
            avg_competitor_price=demand.avg_competitor_price,
            min_competitor_price=demand.min_competitor_price,
            max_competitor_price=demand.max_competitor_price,
            suggested_price=round(suggested, 0),
            adjustment_percent=round(adjustment, 1),
            confidence="high",
            reason=orphan.reason,
            priority=orphan.urgency,
        )
    
    def _suggest_demand_price(
        self,
        date: str,
        base: float,
        is_available: bool,
        demand: DemandAnalysis,
        days_until: int,
    ) -> PriceSuggestion:
        """Generate price based on demand."""
        # Start with demand adjustment
        adjustment = demand.price_adjustment
        
        # Factor in competitor prices
        if demand.avg_competitor_price > 0:
            # Blend your base with competitor average
            competitor_target = demand.avg_competitor_price
            blended = base * (1 - self.competitor_weight) + competitor_target * self.competitor_weight
            
            # Apply demand adjustment to blended price
            suggested = blended * (1 + adjustment)
        else:
            suggested = base * (1 + adjustment)
        
        # Add urgency for close dates with low demand
        if days_until <= 7 and demand.demand_level in [DemandLevel.LOW, DemandLevel.VERY_LOW]:
            urgency_discount = 0.05  # Extra 5% off
            suggested *= (1 - urgency_discount)
            adjustment -= urgency_discount
        
        # Clamp to bounds
        suggested = self._clamp_price(suggested)
        
        # Determine confidence and reason
        confidence = self._determine_confidence(demand, days_until)
        reason = self._build_reason(demand, adjustment, days_until)
        priority = self._determine_priority(demand, days_until, is_available)
        
        return PriceSuggestion(
            date=date,
            current_price=base,
            is_available=is_available,
            demand_level=demand.demand_level.value,
            demand_score=demand.demand_score,
            is_orphan=False,
            days_until=days_until,
            avg_competitor_price=demand.avg_competitor_price,
            min_competitor_price=demand.min_competitor_price,
            max_competitor_price=demand.max_competitor_price,
            suggested_price=round(suggested, 0),
            adjustment_percent=round(adjustment * 100, 1),
            confidence=confidence,
            reason=reason,
            priority=priority,
        )
    
    def _clamp_price(self, price: float) -> float:
        """Ensure price is within bounds."""
        return max(self.min_price, min(self.max_price, price))
    
    def _determine_confidence(self, demand: DemandAnalysis, days_until: int) -> str:
        """Determine confidence level."""
        if demand.total_competitors >= 10 and demand.avg_competitor_price > 0:
            return "high"
        elif demand.total_competitors >= 5:
            return "medium"
        else:
            return "low"
    
    def _build_reason(self, demand: DemandAnalysis, adjustment: float, days_until: int) -> str:
        """Build human-readable reason."""
        parts = []
        
        # Demand level
        level_names = {
            DemandLevel.VERY_HIGH: "Très forte demande",
            DemandLevel.HIGH: "Forte demande",
            DemandLevel.NORMAL: "Demande normale",
            DemandLevel.LOW: "Faible demande",
            DemandLevel.VERY_LOW: "Très faible demande",
        }
        parts.append(level_names.get(demand.demand_level, "Demande inconnue"))
        
        # Occupancy info
        parts.append(f"{demand.occupancy_rate:.0f}% concurrents réservés")
        
        # Adjustment
        if adjustment > 0:
            parts.append(f"+{adjustment*100:.0f}%")
        elif adjustment < 0:
            parts.append(f"{adjustment*100:.0f}%")
        
        return " | ".join(parts)
    
    def _determine_priority(self, demand: DemandAnalysis, days_until: int, is_available: bool) -> str:
        """Determine action priority."""
        if not is_available:
            return "low"  # Already booked
        
        if days_until <= 3 and demand.demand_level in [DemandLevel.LOW, DemandLevel.VERY_LOW]:
            return "critical"
        elif days_until <= 7 and demand.demand_level in [DemandLevel.LOW, DemandLevel.VERY_LOW]:
            return "high"
        elif demand.demand_level == DemandLevel.VERY_HIGH:
            return "high"  # Should increase price
        else:
            return "medium"
    
    def suggest_batch(
        self,
        calendar_days: list,
        demand_analyses: List[DemandAnalysis],
        orphan_nights: List[OrphanNight],
    ) -> List[PriceSuggestion]:
        """
        Generate suggestions for multiple dates.
        
        Args:
            calendar_days: List of CalendarDay from your calendar
            demand_analyses: Demand analysis per date
            orphan_nights: List of detected orphan nights
            
        Returns:
            List of PriceSuggestion, sorted by priority
        """
        # Index demand by date
        demand_by_date = {d.date: d for d in demand_analyses}
        
        # Index orphans by date
        orphan_by_date = {}
        for orphan in orphan_nights:
            for date in orphan.dates:
                orphan_by_date[date] = orphan
        
        suggestions = []
        today = datetime.now()
        
        for day in calendar_days:
            target = datetime.strptime(day.date, "%Y-%m-%d")
            days_until = max(0, (target - today).days)
            
            demand = demand_by_date.get(day.date)
            if not demand:
                continue
            
            orphan = orphan_by_date.get(day.date)
            
            suggestion = self.suggest(
                date=day.date,
                current_price=day.price,
                is_available=day.available,
                demand_analysis=demand,
                orphan_info=orphan,
                days_until=days_until,
            )
            suggestions.append(suggestion)
        
        # Sort by priority
        priority_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
        suggestions.sort(key=lambda s: (priority_order.get(s.priority, 4), s.days_until))
        
        return suggestions
