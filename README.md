# 💰 Price Optimizer

**Dynamic pricing optimizer for Airbnb** - Analyzes competitor availability and suggests optimal prices.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## 🎯 What it does

1. **Detects orphan nights** (1-2 isolated nights between bookings)
2. **Analyzes demand** based on competitor availability
3. **Suggests optimal prices** using supply/demand logic

```
┌─────────────────────────────────────────────────────────────────┐
│                    PRICING LOGIC                                 │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  80%+ concurrents réservés → FORTE DEMANDE  → Prix ↑↑ (+20-30%)│
│  50-80% réservés          → DEMANDE NORMALE → Prix stable       │
│  <50% réservés            → FAIBLE DEMANDE  → Prix ↓ (-10-20%) │
│  Nuit orpheline           → URGENT          → Prix ↓↓ (-30-50%)│
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

## 📦 Installation

```bash
pip install git+https://github.com/rabi3laser/price-optimizer.git
```

## 💻 Usage

### Python API

```python
from price_optimizer import PriceOptimizer

async with PriceOptimizer(currency="EUR") as optimizer:
    result = await optimizer.analyze(
        listing_id="12345678",
        competitor_ids=["111", "222", "333"],
        months=3
    )
    
    result.print_summary()
    
    for rec in result.price_recommendations:
        print(f"{rec['date']}: €{rec['suggested_price']} ({rec['reason']})")
```

### CLI

```bash
price-optimizer analyze 12345678 --months 3
popt analyze 12345678 --output prices.json
```

## 🔗 Related Packages

- [airbnb-scraper](https://github.com/rabi3laser/airbnb-scraper)
- [listing-grader](https://github.com/rabi3laser/hosttools)
- [visibility-doctor](https://github.com/rabi3laser/visibility-doctor)

## 📄 License

MIT License

---

**Made with ❤️ by Rbie - AZUZ Project**
