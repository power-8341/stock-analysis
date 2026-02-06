#!/usr/bin/env python3
"""
A股选股插件 V2.0 - 全面升级
功能：多策略选股、板块统计、股票链接
策略：一进二、龙虎榜、技术指标、热点板块
"""

import sys
import json
import akshare as ak
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Optional


class StockPickerPlugin:
    """A股选股插件 V2.0"""
    
    VERSION = "2.0"
    PLUGIN_NAME = "A股多因子选股插件"
    
    def __init__(self):
        self.results = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'plugin': self.PLUGIN_NAME,
            'version': self.VERSION,
            'strategies': {},
            'market_stats': {}
        }
    
    def get_stock_links(self, code: str) -> Dict[str, str]:
        """获取股票链接"""
        if code.startswith('6'):
            prefix = 'SH'
            exchange = 'sh'
        elif code.startswith('0') or code.startswith('3'):
            prefix = 'SZ'
            exchange = 'sz'
        else:
            prefix = ''
            exchange = ''
        
        return {
            '雪球': f'https://xueqiu.com/S/{prefix}{code}',
            '东方财富': f'https://quote.eastmoney.com/{exchange}{code}.html',
            '同花顺': f'https://stockpage.10jqka.com.cn/{code}/',
            '腾讯': f'https://gu.qq.com/{exchange}{code}'
        }
    
    def strategy_yijiner(self, top_n=30):
        """一进二策略"""
        print("🔍 执行【一进二】选股策略...")
        try:
            yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y%m%d')
            zt_yesterday = ak.stock_zt_pool_previous_em(date=yesterday)
            
            if zt_yesterday.empty:
                return []
            
            picks = []
            for _, row in zt_yesterday.head(top_n).iterrows():
                code = row.get('代码', '')
                picks.append({
                    'code': code,
                    'name': row.get('名称', ''),
                    'industry': row.get('所属行业', '其他'),
                    'yesterday_close': row.get('收盘价', ''),
                    'limit_price': row.get('涨停价', ''),
                    'reason': '【一进二策略】昨日首板涨停，今日关注二板接力机会',
                    'links': self.get_stock_links(code)
                })
            
            self.results['strategies']['一进二'] = picks
            print(f"  ✅ 选出 {len(picks)} 只")
            return picks
        except Exception as e:
            print(f"  ❌ 失败: {e}")
            return []
    
    def strategy_longhubang(self, top_n=20):
        """龙虎榜策略"""
        print("🔍 执行【龙虎榜】选股策略...")
        try:
            df = ak.stock_lhb_detail_em()
            if df.empty:
                return []
            
            picks = []
            seen_codes = set()
            
            for _, row in df.iterrows():
                code = row.get('代码', '')
                if code in seen_codes:
                    continue
                seen_codes.add(code)
                
                name = row.get('名称', '')
                change = row.get('涨跌幅', '')
                interpretation = row.get('解读', '')
                
                if '机构' in str(interpretation):
                    picks.append({
                        'code': code,
                        'name': name,
                        'change': change,
                        'interpretation': interpretation,
                        'industry': row.get('所属行业', '其他'),
                        'reason': f'【龙虎榜策略】{interpretation}',
                        'links': self.get_stock_links(code)
                    })
                
                if len(picks) >= top_n:
                    break
            
            self.results['strategies']['龙虎榜'] = picks
            print(f"  ✅ 选出 {len(picks)} 只")
            return picks
        except Exception as e:
            print(f"  ❌ 失败: {e}")
            return []
    
    def strategy_hot_sectors(self, top_n=20):
        """热点板块龙头策略"""
        print("🔍 执行【热点板块龙头】选股策略...")
        try:
            df_board = ak.stock_board_industry_name_ths()
            picks = []
            hot_sectors = df_board.head(5) if not df_board.empty else pd.DataFrame()
            
            for _, sector in hot_sectors.iterrows():
                sector_name = sector.get('name', '')
                try:
                    stocks = ak.stock_board_industry_cons_em(symbol=sector_name)
                    if not stocks.empty:
                        for _, stock in stocks.head(4).iterrows():
                            code = stock.get('代码', '')
                            picks.append({
                                'code': code,
                                'name': stock.get('名称', ''),
                                'industry': sector_name,
                                'reason': f'【热点板块龙头】{sector_name}板块强势股',
                                'links': self.get_stock_links(code)
                            })
                except:
                    continue
                
                if len(picks) >= top_n:
                    break
            
            self.results['strategies']['热点板块龙头'] = picks
            print(f"  ✅ 选出 {len(picks)} 只")
            return picks
        except Exception as e:
            print(f"  ❌ 失败: {e}")
            return []
    
    def strategy_technical(self, watch_list=None, top_n=25):
        """技术指标多因子策略"""
        print("🔍 执行【技术指标】选股策略...")
        
        if watch_list is None:
            watch_list = [
                '600498', '600519', '000858', '600986', '300750',
                '000333', '002594', '300014', '600036', '000002',
                '600276', '000538', '300122', '600809', '000568',
                '300059', '600030', '300033', '601318', '601398',
                '600887', '002714', '300999', '601012', '002129',
                '300760', '603259', '600436', '000651', '002415',
            ]
        
        picks = []
        for code in watch_list[:top_n]:
            try:
                prefix = 'sh' if code.startswith('6') else 'sz'
                df = ak.stock_zh_a_daily(symbol=f"{prefix}{code}", adjust="qfq")
                
                if len(df) < 30:
                    continue
                
                latest = df.iloc[-1]
                change = round((latest['close'] / df.iloc[-2]['close'] - 1) * 100, 2)
                
                # 计算RSI
                delta = df['close'].diff()
                gain = delta.where(delta > 0, 0).rolling(window=14).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                rs = gain / loss
                rsi = 100 - (100 / (1 + rs))
                rsi_val = rsi.iloc[-1]
                
                # 计算布林带
                ma20 = df['close'].rolling(window=20).mean()
                std20 = df['close'].rolling(window=20).std()
                boll_upper = ma20 + 2 * std20
                boll_lower = ma20 - 2 * std20
                boll_percent = (latest['close'] - boll_lower.iloc[-1]) / (boll_upper.iloc[-1] - boll_lower.iloc[-1]) * 100
                
                # 计算KDJ
                low_min = df['low'].rolling(window=9).min()
                high_max = df['high'].rolling(window=9).max()
                rsv = (df['close'] - low_min) / (high_max - low_min) * 100
                k = rsv.ewm(com=2).mean()
                d = k.ewm(com=2).mean()
                j = 3 * k - 2 * d
                j_val = j.iloc[-1]
                
                signals = []
                score = 0
                
                if rsi_val < 30:
                    signals.append(f"RSI超卖({rsi_val:.1f})")
                    score += 3
                elif rsi_val > 70:
                    signals.append(f"RSI强势({rsi_val:.1f})")
                    score += 2
                
                if boll_percent < 10:
                    signals.append("触及下轨")
                    score += 2
                elif boll_percent > 90:
                    signals.append("突破上轨")
                    score += 2
                
                if j_val < 20:
                    signals.append(f"KDJ低位(J={j_val:.1f})")
                    score += 2
                elif j_val > 80:
                    signals.append(f"KDJ高位(J={j_val:.1f})")
                    score += 1
                
                if score >= 2:
                    picks.append({
                        'code': code,
                        'close': round(latest['close'], 2),
                        'change': change,
                        'rsi': round(rsi_val, 2),
                        'kdj_j': round(j_val, 2),
                        'score': score,
                        'reason': f'【技术指标策略】{" + ".join(signals)}（评分:{score}）',
                        'links': self.get_stock_links(code)
                    })
            except:
                continue
        
        picks.sort(key=lambda x: x['score'], reverse=True)
        self.results['strategies']['技术指标'] = picks
        print(f"  ✅ 选出 {len(picks)} 只")
        return picks
    
    def get_market_stats(self):
        """获取市场统计"""
        print("📊 获取市场统计数据...")
        try:
            df_zt = ak.stock_zt_pool_em()
            zt_list = []
            if not df_zt.empty:
                for _, row in df_zt.iterrows():
                    zt_list.append({
                        'code': row.get('代码', ''),
                        'name': row.get('名称', ''),
                        'industry': row.get('所属行业', '其他'),
                        'price': row.get('最新价', '')
                    })
            
            df_dt = ak.stock_zt_pool_dtgc_em()
            dt_list = []
            if not df_dt.empty:
                for _, row in df_dt.iterrows():
                    dt_list.append({
                        'code': row.get('代码', ''),
                        'name': row.get('名称', ''),
                        'industry': row.get('所属行业', '其他')
                    })
            
            df_lhb = ak.stock_lhb_detail_em()
            lhb_count = len(df_lhb) if not df_lhb.empty else 0
            
            self.results['market_stats'] = {
                'zt_count': len(zt_list),
                'dt_count': len(dt_list),
                'lhb_count': lhb_count,
                'zt_list': zt_list[:50],
                'dt_list': dt_list[:20]
            }
            
            print(f"  ✅ 涨停 {len(zt_list)} / 跌停 {len(dt_list)} / 龙虎榜 {lhb_count}")
        except Exception as e:
            print(f"  ❌ 失败: {e}")
    
    def generate_html_report(self):
        """生成HTML报告"""
        date_str = datetime.now().strftime('%Y-%m-%d')
        
        html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<title>A股选股报告 - {date_str}</title>
<style>
body{{font-family:-apple-system,BlinkMacSystemFont,sans-serif;max-width:1200px;margin:0 auto;padding:20px;background:#f5f5f5}}
.header{{background:linear-gradient(135deg,#667eea,#764ba2);color:white;padding:30px;border-radius:15px;margin-bottom:20px}}
.header h1{{margin:0;font-size:28px}}
.stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:15px;margin-bottom:30px}}
.stat-card{{background:white;padding:20px;border-radius:10px;box-shadow:0 2px 8px rgba(0,0,0,.1);text-align:center}}
.stat-card h3{{margin:0 0 10px;color:#666;font-size:14px}}
.stat-card .number{{font-size:32px;font-weight:bold;color:#333}}
.section{{background:white;padding:25px;border-radius:10px;margin-bottom:20px;box-shadow:0 2px 8px rgba(0,0,0,.1)}}
.section h2{{margin:0 0 20px;color:#333;border-bottom:2px solid #667eea;padding-bottom:10px}}
.stock-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:15px}}
.stock-card{{background:#f8f9fa;padding:15px;border-radius:8px;border-left:4px solid #667eea}}
.stock-card h4{{margin:0 0 5px;font-size:16px}}
.stock-card .industry{{display:inline-block;background:#e3f2fd;color:#1976d2;padding:3px 10px;border-radius:12px;font-size:12px;margin-bottom:8px}}
.stock-card .reason{{color:#333;font-size:13px;margin:8px 0;line-height:1.5}}
.stock-card .links{{display:flex;gap:10px;margin-top:10px;flex-wrap:wrap}}
.stock-card .links a{{color:#667eea;text-decoration:none;font-size:12px;padding:4px 10px;background:white;border-radius:4px;border:1px solid #e0e0e0}}
.stock-card .links a:hover{{background:#667eea;color:white}}
.zt-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:10px}}
.zt-item{{background:#fff3e0;padding:10px;border-radius:6px;text-align:center}}
.zt-item .code{{font-weight:bold;color:#e65100;font-size:13px}}
.zt-item .name{{font-size:12px;color:#333;margin:3px 0}}
.zt-item .industry{{font-size:11px;color:#666}}
</style>
</head>
<body>
<div class="header">
<h1>📊 A股选股报告 - {date_str}</h1>
<p>由 <strong>{self.PLUGIN_NAME} v{self.VERSION}</strong> 生成</p>
</div>
"""
        
        # 统计卡片
        stats = self.results.get('market_stats', {})
        html += f"""
<div class="stats">
<div class="stat-card"><h3>🔥 涨停股</h3><div class="number">{stats.get('zt_count', 0)}</div></div>
<div class="stat-card"><h3>📉 跌停股</h3><div class="number">{stats.get('dt_count', 0)}</div></div>
<div class="stat-card"><h3>📊 龙虎榜</h3><div class="number">{stats.get('lhb_count', 0)}</div></div>
<div class="stat-card"><h3>🎯 选股总数</h3><div class="number">{sum(len(v) for v in self.results['strategies'].values())}</div></div>
</div>
"""
        
        # 涨停列表
        if stats.get('zt_list'):
            html += f"""
<div class="section">
<h2>🔥 今日涨停股（{len(stats['zt_list'])}只）</h2>
<div class="zt-grid">
"""
            for stock in stats['zt_list'][:50]:
                html += f"""
<div class="zt-item">
<div class="code">{stock['code']}</div>
<div class="name">{stock['name']}</div>
<div class="industry">{stock['industry']}</div>
</div>
"""
            html += "</div></div>"
        
        # 各策略选股结果
        for strategy_name, picks in self.results['strategies'].items():
            if not picks:
                continue
            html += f"""
<div class="section">
<h2>🎯 {strategy_name}（{len(picks)}只）</h2>
<div class="stock-grid">
"""
            for pick in picks:
                links_html = ''.join([f'<a href="{url}" target="_blank">{name}</a>' for name, url in pick.get('links', {}).items()])
                industry = pick.get('industry', '其他')
                name = pick.get('name', '')
                html += f"""
<div class="stock-card">
<span class="industry">{industry}</span>
<h4>{pick['code']} {name}</h4>
<div class="reason">{pick['reason']}</div>
<div class="links">{links_html}</div>
</div>
"""
            html += "</div></div>"
        
        html += "</body></html>"
        return html
    
    def run_all(self):
        """运行所有策略"""
        print(f"\n{'='*70}")
        print(f"📊 {self.PLUGIN_NAME} v{self.VERSION}")
        print(f"⏰ {self.results['timestamp']}")
        print('='*70 + '\n')
        
        self.get_market_stats()
        self.strategy_yijiner(30)
        self.strategy_longhubang(20)
        self.strategy_hot_sectors(20)
        self.strategy_technical(top_n=25)
        
        # 保存HTML
        html = self.generate_html_report()
        date_str = datetime.now().strftime("%Y%m%d")
        filename = f'/tmp/stock_report_{date_str}.html'
        with open(filename, 'w', encoding='utf-8') as f:
            f.write(html)
        print(f"\n✅ HTML报告: {filename}")
        
        # 保存JSON
        json_file = f'/tmp/stock_picker_{date_str}.json'
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(self.results, f, ensure_ascii=False, indent=2)
        print(f"✅ JSON数据: {json_file}")
        
        return self.results


if __name__ == "__main__":
    plugin = StockPickerPlugin()
    plugin.run_all()
