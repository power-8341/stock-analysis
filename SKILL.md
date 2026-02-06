---
name: china-stock-analysis
description: Analyze Chinese A-share stocks using AKShare data and Kimi AI analysis. Use when the user wants to analyze Chinese stocks, query stock prices, get technical indicators, or investment analysis. Supports Shanghai (600xxx) and Shenzhen (000xxx/300xxx) stock codes.
---

# China Stock Analysis

AI-powered Chinese A-share stock analysis skill.

## Features

- ✅ Real-time stock quotes
- ✅ K-line data (daily)
- ✅ Technical indicators (MA5, MA10, MA20, MA60)
- ✅ Basic fundamentals (market cap, industry)
- ✅ **Kimi 2.5 AI Analysis** - No external API needed!

## Quick Start

### Analyze a Stock

Simply ask in natural language:
- "分析一下 600519"
- "看看茅台最近走势"
- "分析五粮液 000858"
- "帮我看看比亚迪"

The skill will:
1. Fetch stock data automatically
2. Display price info and moving averages
3. Provide AI analysis and recommendations

### Command Line Usage

```bash
cd /root/.openclaw/workspace/venv_stock
source bin/activate
python /root/.openclaw/workspace/skills/china-stock-analysis/scripts/get_stock_data.py <stock_code> [days]
```

Examples:
```bash
# Get 10 days of data for Kweichow Moutai
python scripts/get_stock_data.py 600519 10

# Get 30 days of data for Wuliangye
python scripts/get_stock_data.py 000858 30
```

## Stock Code Format

| Exchange | Code Pattern | Example |
|----------|-------------|---------|
| Shanghai | 6xxxxxx | 600519 (茅台) |
| Shenzhen (Main) | 0xxxxxx | 000858 (五粮液) |
| Shenzhen (ChiNext) | 3xxxxxx | 300750 (宁德时代) |

## Data Source

- **AKShare**: Free open-source Chinese financial data library
- Real-time and historical data
- No API key required

## How It Works

1. **Data Collection**: Uses AKShare to fetch:
   - Latest price, volume, OHLC
   - Historical K-line data
   - Basic company info (industry, market cap)

2. **Technical Analysis**: Calculates:
   - Moving averages (MA5, MA10, MA20, MA60)
   - Price trends
   - Volume analysis

3. **AI Analysis**: Kimi 2.5 analyzes:
   - Price trends and patterns
   - Support/resistance levels
   - Buy/sell recommendations
   - Risk assessment

## Example Output

```json
{
  "code": "600519",
  "name": "贵州茅台",
  "latest": {
    "date": "2026-02-02",
    "close": 1427.0,
    "open": 1425.0,
    "high": 1458.58,
    "low": 1411.62,
    "volume": 8572427.0
  },
  "moving_averages": {
    "MA5": 1386.48,
    "MA10": 1367.61
  },
  "fundamentals": {
    "total_market_value": 1838583129663.0,
    "industry": "酿酒行业"
  }
}
```

## Dependencies

Pre-installed in `/root/.openclaw/workspace/venv_stock/`:
- akshare
- pandas
- numpy

## Files

```
skills/china-stock-analysis/
├── SKILL.md                    # This file
└── scripts/
    └── get_stock_data.py       # Stock data fetcher
```
