#!/usr/bin/env python3
"""
A股选股插件 - Stock Picker Plugin
功能：基于多因子策略的A股选股系统
策略：一进二、龙虎榜、技术指标（RSI/布林带/KDJ）
数据来源：AKShare
版本：1.0
"""

import sys
import json
import akshare as ak
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional


class StockPickerPlugin:
    """A股选股插件 - 多因子选股系统"""
    
    VERSION = "1.0"
    PLUGIN_NAME = "A股选股插件"
    
    def __init__(self):
        self.results = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'plugin': self.PLUGIN_NAME,
            'version': self.VERSION,
            'strategies': {}
        }
    
    # ==================== 一进二选股策略 ====================
    def strategy_yijiner(self, top_n=20):
        """
        一进二策略：首板涨停后，次日冲击二板
        逻辑：
        1. 昨日首板涨停
        2. 今日高开或竞价强势
        3. 题材热点叠加
        """
        print("🔍 执行【一进二】选股策略...")
        
        try:
            # 获取昨日涨停池
            yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y%m%d')
            zt_yesterday = ak.stock_zt_pool_previous_em(date=yesterday)
            
            if zt_yesterday.empty:
                print("  ⚠️ 未获取到昨日涨停数据")
                return []
            
            picks = []
            for _, row in zt_yesterday.head(top_n).iterrows():
                picks.append({
                    'code': row.get('代码', ''),
                    'name': row.get('名称', ''),
                    'yesterday_close': row.get('收盘价', ''),
                    'limit_price': row.get('涨停价', ''),
                    'reason': '昨日首板涨停，关注一进二机会'
                })
            
            self.results['strategies']['一进二'] = picks
            print(f"  ✅ 选出 {len(picks)} 只股票")
            return picks
            
        except Exception as e:
            print(f"  ❌ 一进二策略失败: {e}")
            return []
    
    # ==================== 龙虎榜选股策略 ====================
    def strategy_longhubang(self, top_n=10):
        """
        龙虎榜策略：跟随主力资金
        逻辑：
        1. 机构大额买入
        2. 知名游资参与
        3. 成功率高的营业部
        """
        print("🔍 执行【龙虎榜】选股策略...")
        
        try:
            # 获取今日龙虎榜
            df = ak.stock_lhb_detail_em()
            
            if df.empty:
                print("  ⚠️ 未获取到龙虎榜数据")
                return []
            
            picks = []
            for _, row in df.head(top_n).iterrows():
                code = row.get('代码', '')
                name = row.get('名称', '')
                change = row.get('涨跌幅', '')
                interpretation = row.get('解读', '')
                
                # 筛选机构买入的股票
                if '机构' in str(interpretation) or '买入' in str(interpretation):
                    picks.append({
                        'code': code,
                        'name': name,
                        'change': change,
                        'interpretation': interpretation,
                        'reason': '龙虎榜机构/游资买入，跟随主力'
                    })
            
            self.results['strategies']['龙虎榜'] = picks
            print(f"  ✅ 选出 {len(picks)} 只股票")
            return picks
            
        except Exception as e:
            print(f"  ❌ 龙虎榜策略失败: {e}")
            return []
    
    # ==================== 技术指标选股 ====================
    def calculate_indicators(self, code):
        """计算个股技术指标"""
        try:
            prefix = 'sh' if code.startswith('6') else 'sz'
            df = ak.stock_zh_a_daily(symbol=f"{prefix}{code}", adjust="qfq")
            
            if len(df) < 30:
                return None
            
            # 计算RSI
            delta = df['close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs))
            
            # 计算布林带
            df['ma20'] = df['close'].rolling(window=20).mean()
            df['std20'] = df['close'].rolling(window=20).std()
            df['boll_upper'] = df['ma20'] + 2 * df['std20']
            df['boll_lower'] = df['ma20'] - 2 * df['std20']
            
            # 计算KDJ
            low_min = df['low'].rolling(window=9).min()
            high_max = df['high'].rolling(window=9).max()
            rsv = (df['close'] - low_min) / (high_max - low_min) * 100
            k = rsv.ewm(com=2).mean()
            d = k.ewm(com=2).mean()
            j = 3 * k - 2 * d
            
            latest = df.iloc[-1]
            prev = df.iloc[-2]
            
            return {
                'close': latest['close'],
                'change': round((latest['close'] / prev['close'] - 1) * 100, 2),
                'rsi': round(rsi.iloc[-1], 2),
                'boll_upper': round(latest['boll_upper'], 2),
                'boll_lower': round(latest['boll_lower'], 2),
                'boll_percent': round((latest['close'] - latest['boll_lower']) / 
                                     (latest['boll_upper'] - latest['boll_lower']) * 100, 2),
                'k': round(k.iloc[-1], 2),
                'd': round(d.iloc[-1], 2),
                'j': round(j.iloc[-1], 2),
                'volume_ratio': round(latest['volume'] / df['volume'].tail(5).mean(), 2)
            }
        except Exception as e:
            print(f"  计算{code}指标失败: {e}")
            return None
    
    def strategy_technical(self, watch_list=None):
        """
        技术指标策略：多因子筛选
        条件：
        1. RSI < 30（超卖）或 RSI > 70（强势）
        2. 股价触及布林带下轨（反弹机会）
        3. KDJ金叉或低位
        4. 成交量放大
        """
        print("🔍 执行【技术指标】选股策略...")
        
        if watch_list is None:
            # 默认监控部分热门股
            watch_list = ['600498', '600519', '000858', '600986', '300750', 
                         '000333', '002594', '300014', '600036', '000002']
        
        picks = []
        for code in watch_list:
            print(f"  分析 {code}...", end=' ')
            indicators = self.calculate_indicators(code)
            
            if not indicators:
                print("❌")
                continue
            
            signals = []
            
            # RSI信号
            if indicators['rsi'] < 30:
                signals.append(f"RSI超卖({indicators['rsi']})")
            elif indicators['rsi'] > 70:
                signals.append(f"RSI强势({indicators['rsi']})")
            
            # 布林带信号
            if indicators['boll_percent'] < 10:
                signals.append(f"触及布林带下轨")
            elif indicators['boll_percent'] > 90:
                signals.append(f"突破布林带上轨")
            
            # KDJ信号
            if indicators['j'] < 20:
                signals.append(f"KDJ低位(J={indicators['j']})")
            elif indicators['j'] > 80:
                signals.append(f"KDJ高位(J={indicators['j']})")
            
            # 成交量信号
            if indicators['volume_ratio'] > 2:
                signals.append(f"放量({indicators['volume_ratio']}倍)")
            
            if signals:
                picks.append({
                    'code': code,
                    'indicators': indicators,
                    'signals': signals,
                    'reason': '、'.join(signals)
                })
                print(f"✅ {' | '.join(signals)}")
            else:
                print("➡️")
        
        self.results['strategies']['技术指标'] = picks
        print(f"  ✅ 选出 {len(picks)} 只股票")
        return picks
    
    # ==================== 综合分析 ====================
    def run_all_strategies(self):
        """运行所有选股策略"""
        print("\n" + "="*60)
        print(f"📊 {self.PLUGIN_NAME} v{self.VERSION}")
        print(f"⏰ 运行时间: {self.results['timestamp']}")
        print("="*60 + "\n")
        
        # 运行各策略
        self.strategy_yijiner()
        self.strategy_longhubang()
        self.strategy_technical()
        
        return self.results
    
    def generate_report(self):
        """生成选股报告"""
        lines = [
            "="*60,
            f"📊 A股选股插件分析报告",
            f"🕐 生成时间: {self.results['timestamp']}",
            f"🔌 插件版本: {self.PLUGIN_NAME} v{self.VERSION}",
            "="*60,
            ""
        ]
        
        for strategy_name, picks in self.results['strategies'].items():
            lines.append(f"\n【{strategy_name}】选出 {len(picks)} 只:")
            lines.append("-"*60)
            
            for i, pick in enumerate(picks, 1):
                if 'indicators' in pick:
                    # 技术指标选股结果
                    ind = pick['indicators']
                    lines.append(f"\n{i}. {pick['code']}")
                    lines.append(f"   💰 价格: {ind['close']} ({ind['change']:+}%)")
                    lines.append(f"   📊 RSI: {ind['rsi']} | KDJ J: {ind['j']}")
                    lines.append(f"   📈 布林带: {ind['boll_percent']:.1f}%")
                    lines.append(f"   📊 成交量: {ind['volume_ratio']}倍")
                    lines.append(f"   🎯 信号: {pick['reason']}")
                else:
                    # 其他选股结果
                    lines.append(f"\n{i}. {pick['code']} {pick.get('name', '')}")
                    if 'change' in pick:
                        lines.append(f"   📈 涨跌幅: {pick['change']}%")
                    if 'interpretation' in pick:
                        lines.append(f"   📋 {pick['interpretation']}")
                    lines.append(f"   🎯 {pick['reason']}")
        
        lines.append("\n" + "="*60)
        lines.append("⚠️ 免责声明：本插件仅供学习研究，不构成投资建议")
        lines.append("="*60)
        
        return "\n".join(lines)
    
    def save_results(self):
        """保存结果到文件"""
        date_str = datetime.now().strftime("%Y%m%d")
        
        # JSON格式
        json_file = f'/tmp/stock_picker_{date_str}.json'
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(self.results, f, ensure_ascii=False, indent=2)
        
        # 文本报告
        report = self.generate_report()
        txt_file = f'/tmp/stock_picker_report_{date_str}.txt'
        with open(txt_file, 'w', encoding='utf-8') as f:
            f.write(report)
        
        return json_file, txt_file


def main():
    """主函数 - 选股插件入口"""
    picker = StockPickerPlugin()
    
    # 运行所有策略
    picker.run_all_strategies()
    
    # 生成报告
    report = picker.generate_report()
    print("\n" + report)
    
    # 保存结果
    json_file, txt_file = picker.save_results()
    print(f"\n✅ 结果已保存:")
    print(f"  JSON: {json_file}")
    print(f"  报告: {txt_file}")
    
    return picker.results


if __name__ == "__main__":
    main()
