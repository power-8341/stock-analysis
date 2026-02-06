#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
China A-Share Stock Analysis Tool
使用AKShare获取数据，直接输出格式化数据供Kimi分析
"""

import sys
import json
from datetime import datetime, timedelta
from typing import Optional, Dict, List

try:
    import akshare as ak
    import pandas as pd
    import numpy as np
except ImportError as e:
    print(f"Error: Required package not installed: {e}")
    print("Please run: pip install akshare pandas numpy")
    sys.exit(1)


def get_exchange_prefix(stock_code: str) -> str:
    """根据股票代码判断交易所前缀"""
    code = str(stock_code).strip()
    if code.startswith(('600', '601', '603', '605', '688')):
        return 'sh'  # 上海
    elif code.startswith(('000', '001', '002', '003', '300', '301')):
        return 'sz'  # 深圳
    return 'sh'  # 默认上海


def format_stock_code(stock_code: str) -> str:
    """格式化股票代码，添加交易所前缀"""
    prefix = get_exchange_prefix(stock_code)
    return f"{prefix}{stock_code}"


def fetch_stock_info(stock_code: str) -> Optional[Dict]:
    """获取股票基本信息"""
    try:
        # 使用akshare获取实时行情
        df = ak.stock_zh_a_spot_em()
        code = str(stock_code).strip()
        
        # 查找对应股票
        stock_row = df[df['代码'] == code]
        if stock_row.empty:
            return None
        
        row = stock_row.iloc[0]
        return {
            'code': code,
            'name': row['名称'],
            'price': float(row['最新价']) if pd.notna(row['最新价']) else None,
            'change_pct': float(row['涨跌幅']) if pd.notna(row['涨跌幅']) else None,
            'change_amount': float(row['涨跌额']) if pd.notna(row['涨跌额']) else None,
            'volume': float(row['成交量']) if pd.notna(row['成交量']) else None,
            'amount': float(row['成交额']) if pd.notna(row['成交额']) else None,
            'high': float(row['最高']) if pd.notna(row['最高']) else None,
            'low': float(row['最低']) if pd.notna(row['最低']) else None,
            'open': float(row['开盘']) if pd.notna(row['开盘']) else None,
            'prev_close': float(row['昨收']) if pd.notna(row['昨收']) else None,
            'pe_ttm': float(row['市盈率-动态']) if pd.notna(row['市盈率-动态']) else None,
            'pb': float(row['市净率']) if pd.notna(row['市净率']) else None,
            'total_market_cap': float(row['总市值']) if pd.notna(row['总市值']) else None,
            'circulating_market_cap': float(row['流通市值']) if pd.notna(row['流通市值']) else None,
            'turnover': float(row['换手率']) if pd.notna(row['换手率']) else None,
            'amplitude': float(row['振幅']) if pd.notna(row['振幅']) else None,
        }
    except Exception as e:
        print(f"Error fetching stock info: {e}", file=sys.stderr)
        return None


def fetch_historical_data(stock_code: str, days: int = 60) -> Optional[pd.DataFrame]:
    """获取历史K线数据"""
    try:
        # 获取日线数据
        df = ak.stock_zh_a_hist(
            symbol=stock_code,
            period="daily",
            start_date=(datetime.now() - timedelta(days=days*2)).strftime('%Y%m%d'),
            end_date=datetime.now().strftime('%Y%m%d'),
            adjust="qfq"  # 前复权
        )
        if df is None or df.empty:
            return None
        return df.tail(days)
    except Exception as e:
        print(f"Error fetching historical data: {e}", file=sys.stderr)
        return None


def calculate_ma(df: pd.DataFrame, period: int) -> Optional[float]:
    """计算移动平均线"""
    if len(df) < period:
        return None
    return float(df['收盘'].tail(period).mean())


def calculate_rsi(df: pd.DataFrame, period: int = 14) -> Optional[float]:
    """计算RSI指标"""
    if len(df) < period + 1:
        return None
    
    prices = df['收盘'].tail(period + 1)
    deltas = prices.diff().dropna()
    
    gains = deltas.where(deltas > 0, 0)
    losses = (-deltas).where(deltas < 0, 0)
    
    avg_gain = gains.mean()
    avg_loss = losses.mean()
    
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    
    rs = avg_gain / avg_loss
    rsi = 100 - (100 / (1 + rs))
    return float(rsi)


def calculate_macd(df: pd.DataFrame) -> Dict:
    """计算MACD指标"""
    if len(df) < 26:
        return {'macd': None, 'signal': None, 'histogram': None, 'trend': 'unknown'}
    
    prices = df['收盘']
    exp1 = prices.ewm(span=12).mean()
    exp2 = prices.ewm(span=26).mean()
    macd = exp1 - exp2
    signal = macd.ewm(span=9).mean()
    histogram = macd - signal
    
    # 判断趋势
    trend = 'neutral'
    if len(histogram) >= 2:
        if histogram.iloc[-1] > 0 and histogram.iloc[-2] < 0:
            trend = 'golden_cross'  # 金叉
        elif histogram.iloc[-1] < 0 and histogram.iloc[-2] > 0:
            trend = 'death_cross'  # 死叉
        elif histogram.iloc[-1] > 0:
            trend = 'bullish'
        else:
            trend = 'bearish'
    
    return {
        'macd': float(macd.iloc[-1]),
        'signal': float(signal.iloc[-1]),
        'histogram': float(histogram.iloc[-1]),
        'trend': trend
    }


def calculate_bollinger_bands(df: pd.DataFrame, period: int = 20) -> Dict:
    """计算布林带"""
    if len(df) < period:
        return {'upper': None, 'middle': None, 'lower': None, 'position': 'unknown'}
    
    prices = df['收盘'].tail(period)
    middle = prices.mean()
    std = prices.std()
    upper = middle + 2 * std
    lower = middle - 2 * std
    
    current_price = df['收盘'].iloc[-1]
    
    # 判断位置
    if current_price > upper:
        position = 'above_upper'  # 突破上轨
    elif current_price < lower:
        position = 'below_lower'  # 突破下轨
    elif current_price > middle:
        position = 'upper_half'  # 上半区
    else:
        position = 'lower_half'  # 下半区
    
    return {
        'upper': float(upper),
        'middle': float(middle),
        'lower': float(lower),
        'position': position,
        'bandwidth': float((upper - lower) / middle * 100)  # 带宽百分比
    }


def calculate_volume_analysis(df: pd.DataFrame) -> Dict:
    """分析成交量"""
    if len(df) < 20:
        return {'avg_volume': None, 'volume_ratio': None, 'trend': 'unknown'}
    
    volumes = df['成交量']
    avg_volume = volumes.tail(20).mean()
    current_volume = volumes.iloc[-1]
    volume_ratio = current_volume / avg_volume if avg_volume > 0 else 1.0
    
    # 判断趋势
    if volume_ratio > 2:
        trend = 'extremely_high'
    elif volume_ratio > 1.5:
        trend = 'high'
    elif volume_ratio > 0.8:
        trend = 'normal'
    elif volume_ratio > 0.5:
        trend = 'low'
    else:
        trend = 'extremely_low'
    
    return {
        'avg_volume': float(avg_volume),
        'current_volume': float(current_volume),
        'volume_ratio': float(volume_ratio),
        'trend': trend
    }


def calculate_atr(df: pd.DataFrame, period: int = 14) -> Optional[float]:
    """计算ATR (Average True Range)"""
    if len(df) < period + 1:
        return None
    
    high = df['最高']
    low = df['最低']
    close = df['收盘']
    
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.tail(period).mean()
    
    return float(atr)


def analyze_stock(stock_code: str) -> Optional[Dict]:
    """完整分析一只股票"""
    # 获取基本信息
    info = fetch_stock_info(stock_code)
    if not info:
        return None
    
    # 获取历史数据
    hist_df = fetch_historical_data(stock_code, days=60)
    if hist_df is None or len(hist_df) < 20:
        return {'info': info, 'technical': None}
    
    # 计算技术指标
    technical = {
        'ma': {
            'ma5': calculate_ma(hist_df, 5),
            'ma10': calculate_ma(hist_df, 10),
            'ma20': calculate_ma(hist_df, 20),
            'ma60': calculate_ma(hist_df, 60),
        },
        'rsi': calculate_rsi(hist_df, 14),
        'macd': calculate_macd(hist_df),
        'bollinger': calculate_bollinger_bands(hist_df, 20),
        'volume': calculate_volume_analysis(hist_df),
        'atr': calculate_atr(hist_df, 14),
        'price_change_5d': None,
        'price_change_20d': None,
    }
    
    # 计算5日和20日涨跌幅
    if len(hist_df) >= 5:
        price_5d_ago = hist_df['收盘'].iloc[-5]
        current_price = hist_df['收盘'].iloc[-1]
        technical['price_change_5d'] = float((current_price - price_5d_ago) / price_5d_ago * 100)
    
    if len(hist_df) >= 20:
        price_20d_ago = hist_df['收盘'].iloc[-20]
        current_price = hist_df['收盘'].iloc[-1]
        technical['price_change_20d'] = float((current_price - price_20d_ago) / price_20d_ago * 100)
    
    return {
        'info': info,
        'technical': technical,
        'data_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }


def format_output_for_kimi(data: Dict) -> str:
    """格式化输出供Kimi分析"""
    if not data:
        return "Error: Unable to fetch stock data"
    
    info = data.get('info', {})
    technical = data.get('technical', {})
    
    output = []
    output.append(f"股票代码: {info.get('code', 'N/A')}")
    output.append(f"股票名称: {info.get('name', 'N/A')}")
    output.append(f"数据时间: {data.get('data_date', 'N/A')}")
    output.append("")
    
    # 基本信息
    output.append("【基本信息】")
    output.append(f"当前价格: {info.get('price')} 元")
    output.append(f"今日涨跌: {info.get('change_pct')}% ({info.get('change_amount')} 元)")
    output.append(f"今日开盘: {info.get('open')} 元")
    output.append(f"今日最高: {info.get('high')} 元")
    output.append(f"今日最低: {info.get('low')} 元")
    output.append(f"昨日收盘: {info.get('prev_close')} 元")
    output.append(f"成交量: {info.get('volume'):.0f} 手")
    output.append(f"成交额: {info.get('amount'):.2f} 万元")
    output.append(f"换手率: {info.get('turnover')}%")
    output.append(f"振幅: {info.get('amplitude')}%")
    output.append("")
    
    if technical:
        output.append("【技术指标】")
        
        # 均线
        ma = technical.get('ma', {})
        output.append(f"MA5:  {ma.get('ma5'):.2f} 元")
        output.append(f"MA10: {ma.get('ma10'):.2f} 元")
        output.append(f"MA20: {ma.get('ma20'):.2f} 元")
        output.append(f"MA60: {ma.get('ma60'):.2f} 元")
        output.append("")
        
        # RSI
        rsi = technical.get('rsi')
        if rsi is not None:
            rsi_status = "超买" if rsi > 70 else "超卖" if rsi < 30 else "中性"
            output.append(f"RSI(14): {rsi:.2f} ({rsi_status})")
        
        # MACD
        macd = technical.get('macd', {})
        output.append(f"MACD: {macd.get('macd', 0):.4f}")
        output.append(f"Signal: {macd.get('signal', 0):.4f}")
        output.append(f"Histogram: {macd.get('histogram', 0):.4f}")
        trend_map = {
            'golden_cross': '金叉 (看涨)',
            'death_cross': '死叉 (看跌)',
            'bullish': '多头趋势',
            'bearish': '空头趋势',
            'neutral': '中性'
        }
        output.append(f"MACD趋势: {trend_map.get(macd.get('trend'), macd.get('trend'))}")
        output.append("")
        
        # 布林带
        bb = technical.get('bollinger', {})
        output.append(f"布林上轨: {bb.get('upper'):.2f} 元")
        output.append(f"布林中轨: {bb.get('middle'):.2f} 元")
        output.append(f"布林下轨: {bb.get('lower'):.2f} 元")
        position_map = {
            'above_upper': '突破上轨',
            'below_lower': '突破下轨',
            'upper_half': '上半区',
            'lower_half': '下半区'
        }
        output.append(f"布林位置: {position_map.get(bb.get('position'), bb.get('position'))}")
        output.append(f"布林带宽: {bb.get('bandwidth'):.2f}%")
        output.append("")
        
        # 成交量
        vol = technical.get('volume', {})
        output.append(f"成交量均量(20日): {vol.get('avg_volume'):.0f} 手")
        output.append(f"今日成交量: {vol.get('current_volume'):.0f} 手")
        output.append(f"量比: {vol.get('volume_ratio'):.2f}x")
        output.append("")
        
        # 涨跌幅统计
        output.append(f"5日涨跌幅: {technical.get('price_change_5d', 0):.2f}%")
        output.append(f"20日涨跌幅: {technical.get('price_change_20d', 0):.2f}%")
        
        if technical.get('atr'):
            output.append(f"ATR(14): {technical.get('atr'):.2f} 元")
    
    return "\n".join(output)


def fetch_market_overview() -> str:
    """获取大盘概览"""
    output = []
    output.append("【A股市场概览】")
    output.append(f"数据时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    output.append("")
    
    # 上证指数
    try:
        sh_index = ak.stock_zh_index_spot_sina()
        sh_row = sh_index[sh_index['代码'] == 'sh000001']
        if not sh_row.empty:
            row = sh_row.iloc[0]
            output.append(f"上证指数: {row['最新价']} ({row['涨跌幅']}%)")
            output.append(f"  最高: {row['最高']} | 最低: {row['最低']} | 成交额: {row['成交额']}")
            output.append("")
    except Exception as e:
        output.append(f"上证指数数据获取失败: {e}")
        output.append("")
    
    # 深证成指
    try:
        if 'sh_index' in dir():
            sz_row = sh_index[sh_index['代码'] == 'sz399001']
            if not sz_row.empty:
                row = sz_row.iloc[0]
                output.append(f"深证成指: {row['最新价']} ({row['涨跌幅']}%)")
                output.append(f"  最高: {row['最高']} | 最低: {row['最低']} | 成交额: {row['成交额']}")
                output.append("")
    except Exception as e:
        output.append(f"深证成指数据获取失败: {e}")
        output.append("")
    
    # 创业板指
    try:
        if 'sh_index' in dir():
            cy_row = sh_index[sh_index['代码'] == 'sz399006']
            if not cy_row.empty:
                row = cy_row.iloc[0]
                output.append(f"创业板指: {row['最新价']} ({row['涨跌幅']}%)")
                output.append(f"  最高: {row['最高']} | 最低: {row['最低']} | 成交额: {row['成交额']}")
                output.append("")
    except Exception as e:
        output.append(f"创业板指数据获取失败: {e}")
        output.append("")
    
    # 涨跌家数统计
    try:
        spot_df = ak.stock_zh_a_spot_em()
        up_count = len(spot_df[spot_df['涨跌幅'] > 0])
        down_count = len(spot_df[spot_df['涨跌幅'] < 0])
        flat_count = len(spot_df[spot_df['涨跌幅'] == 0])
        
        output.append(f"涨跌统计:")
        output.append(f"  上涨: {up_count} 家")
        output.append(f"  下跌: {down_count} 家")
        output.append(f"  平盘: {flat_count} 家")
        output.append("")
        
        # 涨跌停统计
        limit_up = len(spot_df[spot_df['涨跌幅'] >= 9.9])
        limit_down = len(spot_df[spot_df['涨跌幅'] <= -9.9])
        output.append(f"涨跌停统计:")
        output.append(f"  涨停: {limit_up} 家")
        output.append(f"  跌停: {limit_down} 家")
        
    except Exception as e:
        output.append(f"涨跌统计获取失败: {e}")
    
    return "\n".join(output)


def main():
    if len(sys.argv) < 2:
        print("Usage: python stock_analyzer.py <command> [args]")
        print("")
        print("Commands:")
        print("  analyze <stock_code>     分析单只股票")
        print("  quote <stock_code>       获取股票报价")
        print("  market                   获取大盘概览")
        print("")
        print("Examples:")
        print("  python stock_analyzer.py analyze 600519")
        print("  python stock_analyzer.py analyze 600519,000858")
        print("  python stock_analyzer.py quote 300750")
        print("  python stock_analyzer.py market")
        sys.exit(1)
    
    command = sys.argv[1]
    
    if command == "analyze":
        if len(sys.argv) < 3:
            print("Error: Please provide stock code(s)")
            sys.exit(1)
        
        codes = sys.argv[2].split(',')
        
        for code in codes:
            code = code.strip()
            if not code:
                continue
            
            print(f"\n{'='*60}")
            print(f"分析股票: {code}")
            print(f"{'='*60}\n")
            
            result = analyze_stock(code)
            if result:
                print(format_output_for_kimi(result))
            else:
                print(f"Error: Failed to analyze stock {code}")
    
    elif command == "quote":
        if len(sys.argv) < 3:
            print("Error: Please provide stock code")
            sys.exit(1)
        
        code = sys.argv[2].strip()
        info = fetch_stock_info(code)
        if info:
            print(f"\n股票: {info['name']} ({info['code']})")
            print(f"价格: {info['price']} 元")
            print(f"涨跌: {info['change_pct']}% ({info['change_amount']} 元)")
            print(f"最高: {info['high']} | 最低: {info['low']}")
            print(f"成交量: {info['volume']:.0f} 手")
            print(f"换手率: {info['turnover']}%")
        else:
            print(f"Error: Failed to fetch quote for {code}")
    
    elif command == "market":
        print(fetch_market_overview())
    
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
