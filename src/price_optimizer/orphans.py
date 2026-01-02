"""
Orphan Night Detector
=====================

Detects isolated available nights between blocked periods.
These "orphan nights" are hard to book and should be discounted.

Definition:
- 1-2 consecutive available nights
- Blocked before AND after
- Results in lost revenue if not booked
"""

from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from typing import List, Optional

# Import from airbnb-scraper
from airbnb_scraper import ListingCalendar, CalendarDay


@dataclass
class OrphanNight:
    """An orphan night period."""
    dates: List[str]  # List of dates (YYYY-MM-DD)
    length: int  # Number of nights (1 or 2)
    current_prices: List[float]  # Current price per night
    avg_current_price: float
    
    # Context
    days_until: int  # Days until first orphan date
    blocked_before_date: str  # Last blocked date before
    blocked_after_date: str  # First blocked date after
    
    # Suggestion
    urgency: str  # critical, high, medium
    suggested_discount: float  # e.g., 0.4 = 40% off
    suggested_price: float
    reason: str
    
    def to_dict(self) -> dict:
        return asdict(self)


class OrphanDetector:
    """
    Detects orphan nights in a calendar.
    
    Example:
        detector = OrphanDetector()
        orphans = detector.detect(my_calendar)
        
        for orphan in orphans:
            print(f"🔴 {orphan.dates}: suggest €{orphan.suggested_price}")
    """
    
    def __init__(
        self,
        max_gap_nights: int = 2,
        base_discount_1_night: float = 0.40,  # 40% off for 1 night
        base_discount_2_nights: float = 0.30,  # 30% off for 2 nights
        urgency_bonus_7_days: float = 0.10,  # Extra 10% if < 7 days away
        urgency_bonus_3_days: float = 0.15,  # Extra 15% if < 3 days away
    ):
        self.max_gap_nights = max_gap_nights
        self.base_discount_1_night = base_discount_1_night
        self.base_discount_2_nights = base_discount_2_nights
        self.urgency_bonus_7_days = urgency_bonus_7_days
        self.urgency_bonus_3_days = urgency_bonus_3_days
    
    def detect(self, calendar: ListingCalendar) -> List[OrphanNight]:
        """
        Detect all orphan nights in a calendar.
        
        Args:
            calendar: ListingCalendar from airbnb-scraper
            
        Returns:
            List of OrphanNight objects
        """
        orphans = []
        days = sorted(calendar.days, key=lambda d: d.date)
        
        if len(days) < 3:
            return orphans
        
        today = datetime.now().strftime("%Y-%m-%d")
        
        i = 0
        while i < len(days):
            # Skip if not available
            if not days[i].available:
                i += 1
                continue
            
            # Found an available day, count consecutive available days
            gap_start = i
            gap_length = 0
            
            while i < len(days) and days[i].available:
                gap_length += 1
                i += 1
                
                # Stop if gap is too long (not an orphan)
                if gap_length > self.max_gap_nights:
                    break
            
            # Check if it's a true orphan (blocked before AND after)
            if gap_length > self.max_gap_nights:
                continue
            
            # Must have blocked days before and after
            blocked_before = gap_start > 0 and not days[gap_start - 1].available
            blocked_after = i < len(days) and not days[i].available
            
            if not (blocked_before and blocked_after):
                continue
            
            # It's an orphan! Build the OrphanNight object
            orphan_days = days[gap_start:gap_start + gap_length]
            dates = [d.date for d in orphan_days]
            prices = [d.price for d in orphan_days if d.price > 0]
            avg_price = sum(prices) / len(prices) if prices else 0
            
            # Calculate days until
            first_date = datetime.strptime(dates[0], "%Y-%m-%d")
            today_dt = datetime.strptime(today, "%Y-%m-%d")
            days_until = (first_date - today_dt).days
            
            # Determine urgency and discount
            urgency, discount = self._calculate_discount(gap_length, days_until)
            suggested_price = round(avg_price * (1 - discount), 0)
            
            # Build reason
            reason = self._build_reason(gap_length, days_until, discount)
            
            orphans.append(OrphanNight(
                dates=dates,
                length=gap_length,
                current_prices=prices,
                avg_current_price=avg_price,
                days_until=max(0, days_until),
                blocked_before_date=days[gap_start - 1].date,
                blocked_after_date=days[i].date if i < len(days) else "",
                urgency=urgency,
                suggested_discount=discount,
                suggested_price=suggested_price,
                reason=reason,
            ))
        
        # Sort by urgency (most urgent first)
        urgency_order = {"critical": 0, "high": 1, "medium": 2}
        orphans.sort(key=lambda o: (urgency_order.get(o.urgency, 3), o.days_until))
        
        return orphans
    
    def _calculate_discount(
        self,
        gap_length: int,
        days_until: int,
    ) -> tuple:
        """
        Calculate discount based on gap length and urgency.
        
        Returns:
            (urgency_level, total_discount)
        """
        # Base discount based on gap length
        if gap_length == 1:
            base_discount = self.base_discount_1_night
        else:
            base_discount = self.base_discount_2_nights
        
        # Add urgency bonus
        urgency_bonus = 0
        if days_until <= 3:
            urgency = "critical"
            urgency_bonus = self.urgency_bonus_3_days
        elif days_until <= 7:
            urgency = "high"
            urgency_bonus = self.urgency_bonus_7_days
        else:
            urgency = "medium"
        
        total_discount = min(base_discount + urgency_bonus, 0.60)  # Max 60% off
        
        return urgency, total_discount
    
    def _build_reason(self, gap_length: int, days_until: int, discount: float) -> str:
        """Build human-readable reason."""
        parts = []
        
        if gap_length == 1:
            parts.append("Nuit isolée entre réservations")
        else:
            parts.append(f"Gap de {gap_length} nuits entre réservations")
        
        if days_until <= 3:
            parts.append("URGENT: < 3 jours")
        elif days_until <= 7:
            parts.append("< 7 jours")
        
        parts.append(f"Réduction: -{discount*100:.0f}%")
        
        return " | ".join(parts)
    
    def summarize(self, orphans: List[OrphanNight]) -> dict:
        """Generate summary statistics."""
        if not orphans:
            return {
                "total_orphans": 0,
                "total_nights": 0,
                "critical_count": 0,
                "potential_revenue_loss": 0,
            }
        
        return {
            "total_orphans": len(orphans),
            "total_nights": sum(o.length for o in orphans),
            "critical_count": sum(1 for o in orphans if o.urgency == "critical"),
            "high_count": sum(1 for o in orphans if o.urgency == "high"),
            "medium_count": sum(1 for o in orphans if o.urgency == "medium"),
            "potential_revenue_loss": sum(o.avg_current_price * o.length for o in orphans),
            "potential_revenue_discounted": sum(o.suggested_price * o.length for o in orphans),
        }
