"""
Price Optimizer - Main Orchestrator
====================================

Combines all components to provide complete pricing optimization:
1. Fetch your calendar
2. Fetch competitor calendars
3. Detect orphan nights
4. Analyze demand
5. Generate price suggestions
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Dict, Optional

# Import from airbnb-scraper
from airbnb_scraper import (
    AirbnbScraper,
    CalendarScraper,
    ListingCalendar,
    ListingBasic,
)

# Import from this package
from .orphans import OrphanDetector, OrphanNight
from .demand import DemandAnalyzer, DemandAnalysis
from .pricing import PriceSuggester, PriceSuggestion

logger = logging.getLogger(__name__)


@dataclass
class OptimizationResult:
    """Complete optimization result."""
    listing_id: str
    currency: str
    analyzed_at: str
    
    # Date range
    start_date: str
    end_date: str
    total_days: int
    
    # Your calendar stats
    your_available_days: int
    your_blocked_days: int
    your_avg_price: float
    
    # Competitor stats
    competitors_count: int
    competitor_avg_occupancy: float
    competitor_avg_price: float
    
    # Orphan nights
    orphan_nights: List[Dict]
    orphan_nights_count: int
    orphan_total_nights: int
    
    # Demand summary
    demand_summary: Dict
    
    # Price recommendations
    price_recommendations: List[Dict]
    recommendations_count: int
    
    # Revenue projection
    current_revenue_estimate: float
    optimized_revenue_estimate: float
    potential_gain: float
    potential_gain_percent: float
    
    def to_dict(self) -> dict:
        return {
            "listing_id": self.listing_id,
            "currency": self.currency,
            "analyzed_at": self.analyzed_at,
            "period": {
                "start_date": self.start_date,
                "end_date": self.end_date,
                "total_days": self.total_days,
            },
            "your_calendar": {
                "available_days": self.your_available_days,
                "blocked_days": self.your_blocked_days,
                "avg_price": round(self.your_avg_price, 2),
            },
            "competitors": {
                "count": self.competitors_count,
                "avg_occupancy": round(self.competitor_avg_occupancy, 1),
                "avg_price": round(self.competitor_avg_price, 2),
            },
            "orphan_nights": {
                "count": self.orphan_nights_count,
                "total_nights": self.orphan_total_nights,
                "details": self.orphan_nights,
            },
            "demand_summary": self.demand_summary,
            "recommendations": {
                "count": self.recommendations_count,
                "details": self.price_recommendations,
            },
            "revenue_projection": {
                "current_estimate": round(self.current_revenue_estimate, 0),
                "optimized_estimate": round(self.optimized_revenue_estimate, 0),
                "potential_gain": round(self.potential_gain, 0),
                "potential_gain_percent": round(self.potential_gain_percent, 1),
            },
        }
    
    def print_summary(self):
        """Print human-readable summary."""
        print(f"""
{'=' * 60}
💰 PRICE OPTIMIZER - ANALYSIS
{'=' * 60}

📅 PÉRIODE ANALYSÉE
{'-' * 40}
  Dates:           {self.start_date} → {self.end_date}
  Jours totaux:    {self.total_days}
  Concurrents:     {self.competitors_count}

📊 VOTRE CALENDRIER
{'-' * 40}
  Jours disponibles:  {self.your_available_days}
  Jours bloqués:      {self.your_blocked_days}
  Prix moyen:         €{self.your_avg_price:.0f}

📈 CONCURRENTS
{'-' * 40}
  Occupation moyenne: {self.competitor_avg_occupancy:.0f}%
  Prix moyen:         €{self.competitor_avg_price:.0f}
""")
        
        if self.orphan_nights:
            print(f"🔴 NUITS ORPHELINES DÉTECTÉES: {self.orphan_nights_count}")
            print("-" * 40)
            for orphan in self.orphan_nights[:5]:
                dates = ", ".join(orphan['dates'])
                print(f"  • {dates} ({orphan['length']} nuit(s))")
                print(f"    Prix actuel: €{orphan['avg_current_price']:.0f} → Suggéré: €{orphan['suggested_price']:.0f}")
                print(f"    Raison: {orphan['reason']}")
            print()
        
        print(f"""
💡 PROJECTION REVENUS
{'-' * 40}
  Revenus actuels estimés:  €{self.current_revenue_estimate:.0f}
  Revenus optimisés:        €{self.optimized_revenue_estimate:.0f}
  Gain potentiel:           +€{self.potential_gain:.0f} (+{self.potential_gain_percent:.0f}%)
""")


class PriceOptimizer:
    """
    Main price optimization class.
    
    Example:
        async with PriceOptimizer(currency="EUR") as optimizer:
            result = await optimizer.analyze(
                listing_id="12345678",
                months=3
            )
            
            result.print_summary()
            
            # Get all recommendations
            for rec in result.price_recommendations:
                if rec['priority'] in ['critical', 'high']:
                    print(f"{rec['date']}: €{rec['suggested_price']} ({rec['reason']})")
    """
    
    def __init__(
        self,
        currency: str = "EUR",
        locale: str = "en",
        market_radius_km: float = 5.0,
        max_competitors: int = 15,
    ):
        self.currency = currency
        self.locale = locale
        self.market_radius_km = market_radius_km
        self.max_competitors = max_competitors
        
        self._scraper: Optional[AirbnbScraper] = None
        self._cal_scraper: Optional[CalendarScraper] = None
        
        self._orphan_detector = OrphanDetector()
        self._demand_analyzer = DemandAnalyzer()
    
    async def __aenter__(self):
        self._scraper = AirbnbScraper(currency=self.currency, locale=self.locale)
        self._cal_scraper = CalendarScraper(currency=self.currency, locale=self.locale)
        return self
    
    async def __aexit__(self, *args):
        if self._scraper:
            await self._scraper.close()
        if self._cal_scraper:
            await self._cal_scraper.close()
    
    async def analyze(
        self,
        listing_id: str,
        competitor_ids: Optional[List[str]] = None,
        months: int = 3,
        verbose: bool = True,
    ) -> OptimizationResult:
        """
        Analyze pricing for a listing.
        
        Args:
            listing_id: Your Airbnb listing ID
            competitor_ids: List of competitor IDs (auto-discover if None)
            months: Number of months to analyze
            verbose: Print progress
            
        Returns:
            OptimizationResult with recommendations
        """
        if verbose:
            print(f"\n{'=' * 60}")
            print("💰 PRICE OPTIMIZER - Analysis in progress...")
            print(f"{'=' * 60}")
        
        # Step 1: Get your listing details and calendar
        if verbose:
            print("\n📅 Step 1: Fetching your calendar...")
        
        your_calendar = await self._cal_scraper.get_calendar(listing_id, months=months)
        
        if verbose:
            print(f"   ✅ {your_calendar.total_days} days, {your_calendar.available_days} available")
        
        # Step 2: Find competitors if not provided
        if not competitor_ids:
            if verbose:
                print("\n🔍 Step 2: Finding competitors...")
            
            competitor_ids = await self._find_competitors(listing_id)
            
            if verbose:
                print(f"   ✅ Found {len(competitor_ids)} competitors")
        
        # Step 3: Fetch competitor calendars
        if verbose:
            print("\n📆 Step 3: Fetching competitor calendars...")
        
        competitor_calendars = await self._cal_scraper.get_calendars_batch(
            competitor_ids, months=months, max_concurrent=5
        )
        
        if verbose:
            print(f"   ✅ Got {len(competitor_calendars)} competitor calendars")
        
        calendars_list = list(competitor_calendars.values())
        
        # Step 4: Detect orphan nights
        if verbose:
            print("\n🔴 Step 4: Detecting orphan nights...")
        
        orphans = self._orphan_detector.detect(your_calendar)
        
        if verbose:
            print(f"   ✅ Found {len(orphans)} orphan periods ({sum(o.length for o in orphans)} nights)")
        
        # Step 5: Analyze demand
        if verbose:
            print("\n📈 Step 5: Analyzing demand...")
        
        start_date = your_calendar.days[0].date if your_calendar.days else datetime.now().strftime("%Y-%m-%d")
        end_date = your_calendar.days[-1].date if your_calendar.days else (datetime.now() + timedelta(days=90)).strftime("%Y-%m-%d")
        
        demand_analyses = self._demand_analyzer.analyze_range(
            calendars_list, start_date, end_date
        )
        
        demand_summary = self._demand_analyzer.summarize(demand_analyses)
        
        if verbose:
            print(f"   ✅ Analyzed {len(demand_analyses)} dates")
            print(f"   ✅ Avg demand score: {demand_summary.get('avg_demand_score', 0):.0f}")
        
        # Step 6: Generate price suggestions
        if verbose:
            print("\n💰 Step 6: Generating price suggestions...")
        
        suggester = PriceSuggester(
            base_price=your_calendar.avg_price if your_calendar.avg_price > 0 else 100
        )
        
        suggestions = suggester.suggest_batch(
            calendar_days=your_calendar.days,
            demand_analyses=demand_analyses,
            orphan_nights=orphans,
        )
        
        # Filter to actionable suggestions only (available days)
        actionable = [s for s in suggestions if s.is_available]
        
        if verbose:
            critical = sum(1 for s in actionable if s.priority == "critical")
            high = sum(1 for s in actionable if s.priority == "high")
            print(f"   ✅ {len(actionable)} recommendations ({critical} critical, {high} high priority)")
        
        # Step 7: Calculate revenue projections
        current_revenue = sum(
            d.price for d in your_calendar.days if d.available and d.price > 0
        )
        
        optimized_revenue = sum(
            s.suggested_price for s in actionable if s.suggested_price > 0
        )
        
        # Adjust for blocked days (assume they were booked at current price)
        blocked_revenue = sum(
            d.price for d in your_calendar.days if not d.available and d.price > 0
        )
        
        # Competitor stats
        comp_avg_occupancy = sum(c.occupancy_rate for c in calendars_list) / len(calendars_list) if calendars_list else 0
        comp_avg_price = sum(c.avg_price for c in calendars_list if c.avg_price > 0) / max(1, sum(1 for c in calendars_list if c.avg_price > 0))
        
        # Build result
        result = OptimizationResult(
            listing_id=listing_id,
            currency=self.currency,
            analyzed_at=datetime.utcnow().isoformat(),
            start_date=start_date,
            end_date=end_date,
            total_days=your_calendar.total_days,
            your_available_days=your_calendar.available_days,
            your_blocked_days=your_calendar.blocked_days,
            your_avg_price=your_calendar.avg_price,
            competitors_count=len(competitor_ids),
            competitor_avg_occupancy=comp_avg_occupancy,
            competitor_avg_price=comp_avg_price,
            orphan_nights=[o.to_dict() for o in orphans],
            orphan_nights_count=len(orphans),
            orphan_total_nights=sum(o.length for o in orphans),
            demand_summary=demand_summary,
            price_recommendations=[s.to_dict() for s in actionable],
            recommendations_count=len(actionable),
            current_revenue_estimate=current_revenue,
            optimized_revenue_estimate=optimized_revenue,
            potential_gain=optimized_revenue - current_revenue,
            potential_gain_percent=((optimized_revenue - current_revenue) / current_revenue * 100) if current_revenue > 0 else 0,
        )
        
        if verbose:
            result.print_summary()
        
        return result
    
    async def _find_competitors(
        self,
        listing_id: str,
    ) -> List[str]:
        """
        Find competitors near a listing.
        """
        # Get listing details for location
        details = await self._scraper.get_listing_details(listing_id)
        if not details or not details.latitude or not details.longitude:
            return []
        
        # Search nearby
        delta = self.market_radius_km / 111  # km to degrees
        competitors = await self._scraper.search_by_bounds(
            ne_lat=details.latitude + delta,
            ne_lng=details.longitude + delta,
            sw_lat=details.latitude - delta,
            sw_lng=details.longitude - delta,
            max_listings=self.max_competitors + 5,  # Extra buffer
        )
        
        # Filter out self
        competitor_ids = [
            c.airbnb_id for c in competitors 
            if c.airbnb_id != listing_id
        ][:self.max_competitors]
        
        return competitor_ids


# Convenience function
async def optimize_pricing(
    listing_id: str,
    currency: str = "EUR",
    months: int = 3,
) -> OptimizationResult:
    """
    Quick function to optimize pricing.
    
    Example:
        from price_optimizer import optimize_pricing
        result = await optimize_pricing("12345678")
    """
    async with PriceOptimizer(currency=currency) as optimizer:
        return await optimizer.analyze(listing_id, months=months)
