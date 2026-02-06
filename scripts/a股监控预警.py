#!/usr/bin/env python3
"""
A股量化预警系统 - 中国市场专用
功能：个股监控、龙虎榜、资金流向、自动预警
"""

import sys
import json
import akshare as ak
import pandas as pd
from datetime import datetime, timedelta

class StockMonitor:
    def __init__(self):
        self.alerts = []
        
    def get_stock_realtime(self, code):
        """获取个股实时数据（使用历史数据替代）"""
        try:
            prefix = 'sh' if code.startswith('6') else 'sz'
            df = ak.stock_zh_a_daily(symbol=f"{prefix}{code}", adjust="qfq")
            if df.empty:
                return None
            latest = df.iloc[-1]
            prev = df.iloc[-2]
            change = round((latest['close'] / prev['close'] - 1) * 100, 2)
            return {
                'code': code,
                'close': round(latest['close'], 2),
                'open': round(latest['open'], 2),
                'high': round(latest['high'], 2),
                'low': round(latest['low'], 2),
                'volume': int(latest['volume']),
                'change': change,
                'date': str(df.index[-1])
            }
        except Exception as e:
            print(f"获取{code}数据失败: {e}")
            return None
    
    def check_price_alert(self, code, threshold_up=5, threshold_down=-5):
        """价格异动预警"""
        data = self.get_stock_realtime(code)
        if not data:
            return None
            
        if data['change'] >= threshold_up:
            self.alerts.append({
                'type': 'price_up',
                'code': code,
                'message': f"🚀 {code} 大涨 {data['change']}%",
                'data': data
            })
        elif data['change'] <= threshold_down:
            self.alerts.append({
                'type': 'price_down',
                'code': code,
                'message': f"📉 {code} 大跌 {data['change']}%",
                'data': data
            })
        return data
    
    def get_longhubang(self, top_n=10):
        """获取龙虎榜数据"""
        try:
            df = ak.stock_lhb_detail_em()
            if df.empty:
                return []
            
            # 取最新的前N条
            latest = df.head(top_n)
            results = []
            for _, row in latest.iterrows():
                results.append({
                    'code': row.get('代码', ''),
                    'name': row.get('名称', ''),
                    'close': row.get('收盘价', ''),
                    'change': row.get('涨跌幅', ''),
                    'interpretation': row.get('解读', '')
                })
            return results
        except Exception as e:
            print(f"获取龙虎榜失败: {e}")
            return []
    
    def get_zt_pool(self):
        """获取涨停池"""
        try:
            df = ak.stock_zt_pool_em()
            if df.empty:
                return []
            return df.to_dict('records')
        except Exception as e:
            print(f"获取涨停池失败: {e}")
            return []
    
    def analyze_market(self):
        """市场综合分析"""
        report = {
            'time': datetime.now().strftime('%Y-%m-%d %H:%M'),
            'alerts': self.alerts,
            'longhubang': self.get_longhubang(5),
            'zt_count': len(self.get_zt_pool())
        }
        return report
    
    def format_report(self, report):
        """格式化报告"""
        lines = [
            f"📊 A股监控报告 - {report['time']}",
            "=" * 40,
            ""
        ]
        
        # 预警信息
        if report['alerts']:
            lines.append("🚨 预警信息:")
            for alert in report['alerts']:
                lines.append(f"  {alert['message']}")
            lines.append("")
        else:
            lines.append("✅ 无异常波动")
            lines.append("")
        
        # 龙虎榜
        if report['longhubang']:
            lines.append("🔥 龙虎榜（前5）:")
            for item in report['longhubang'][:5]:
                lines.append(f"  {item['code']} {item['name']}: {item['change']}%")
                if item['interpretation']:
                    lines.append(f"    📌 {item['interpretation']}")
            lines.append("")
        
        # 涨停统计
        lines.append(f"📈 涨停股数量: {report['zt_count']} 只")
        
        return "\n".join(lines)


def main():
    monitor = StockMonitor()
    
    # 监控自选股（主人可以修改这个列表）
    watch_list = ['600498', '600519', '000858', '600986']
    
    print("🔍 开始监控股票...")
    
    # 检查每只股票
    for code in watch_list:
        print(f"  检查 {code}...")
        monitor.check_price_alert(code, threshold_up=5, threshold_down=-5)
    
    # 生成报告
    report = monitor.analyze_market()
    output = monitor.format_report(report)
    
    print("\n" + output)
    
    # 保存JSON报告
    date_str = datetime.now().strftime("%Y%m%d")
    with open(f'/tmp/stock_report_{date_str}.json', 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    
    return report


if __name__ == "__main__":
    main()
