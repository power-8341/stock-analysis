#!/usr/bin/env python3
"""
Simple stock fetcher for quick analysis
"""
import sys
import akshare as ak
import pandas as pd

def get_stock_data(stock_code, days=10):
    # Get basic info
    try:
        info_df = ak.stock_individual_info_em(symbol=stock_code)
        info = dict(zip(info_df['item'], info_df['value']))
        name = info.get('股票简称', stock_code)
    except:
        name = stock_code
        info = {}
    
    # Get daily data
    try:
        prefix = 'sh' if stock_code.startswith('6') else 'sz'
        df = ak.stock_zh_a_daily(symbol=f"{prefix}{stock_code}", adjust="qfq")
        df = df.tail(days)
        
        # Calculate MA
        ma5 = round(df['close'].tail(5).mean(), 2) if len(df) >= 5 else None
        ma10 = round(df['close'].tail(10).mean(), 2) if len(df) >= 10 else None
        ma20 = round(df['close'].tail(20).mean(), 2) if len(df) >= 20 else None
        
        latest = df.iloc[-1]
        prev = df.iloc[-2] if len(df) >= 2 else latest
        change = round((latest['close'] - prev['close']) / prev['close'] * 100, 2)
        
        print(f"股票: {name} ({stock_code})")
        print(f"最新价: {latest['close']} 元")
        print(f"涨跌幅: {change}%")
        print(f"开盘: {latest['open']} | 最高: {latest['high']} | 最低: {latest['low']}")
        print(f"成交量: {int(latest['volume']/10000)} 万股")
        print(f"MA5: {ma5} | MA10: {ma10} | MA20: {ma20}")
        print(f"行业: {info.get('行业', 'N/A')}")
        print(f"市值: {info.get('总市值', 'N/A')}")
        print("\n近5日走势:")
        for _, row in df.tail(5).iterrows():
            print(f"  {row['date']}: 收{row['close']}  成{int(row['volume']/10000)}万股")
            
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python quick_fetch.py <stock_code>")
        sys.exit(1)
    get_stock_data(sys.argv[1])
