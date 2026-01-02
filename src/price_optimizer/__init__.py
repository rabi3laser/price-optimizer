"""
Price Optimizer - Dynamic Pricing for Airbnb
=============================================

Analyzes competitor availability and suggests optimal prices.

Features:
- Orphan night detection (1-2 isolated nights)
- Demand analysis based on competitor availability
- Smart price suggestions using supply/demand logic

Quick Start:
-----------
```python
from price_optimizer import PriceOptimizer

async with PriceOptimizer(currency="EUR") as optimizer:
    result = await optimizer.analyze(
        listing_id="12345678",
        months=3
    )
    
    result.print_summary()
    
    for orphan in result.orphan_nights:
        print(f"🔴 Orphan: {orphan['dates']} - €{orphan['suggested_price']}")
```
"""

__version__ = "1.0.0"
__author__ = "Rbie - AZUZ Project"

from .optimizer import PriceOptimizer, OptimizationResult
from .demand import DemandAnalyzer, DemandLevel
from .orphans import OrphanDetector, OrphanNight
from .pricing import PriceSuggester, PriceSuggestion

__all__ = [
    "PriceOptimizer",
    "OptimizationResult",
    "DemandAnalyzer",
    "DemandLevel",
    "OrphanDetector",
    "OrphanNight",
    "PriceSuggester",
    "PriceSuggestion",
]
