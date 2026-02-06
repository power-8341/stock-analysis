#!/usr/bin/env python3
"""
A股量化复盘系统 V2.0 - 数据全面升级
功能：全面的A股数据监控和复盘分析
定时：每天下午16:00自动运行
"""

import sys
import json
import akshare as ak
import pandas as pd
from datetime import datetime, timedelta

class StockAnalyzer:
    """A股全面分析器"""
    
    def __init__(self):
        self.report = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'market_overview': {},
            'hot_sectors': [],
            'dragon_list': [],
            'zt_pool': [],
            'dt_pool': [],
            'watch_list': []
        }
    
    def get_market_overview(self):
        """大盘概览 - 三大指数（使用实时数据）"""
        try:
            # 使用新浪实时指数接口获取今日数据
            df = ak.stock_zh_index_spot_sina()
            
            indices = {
                '上证指数': 'sh000001',
                '深证成指': 'sz399001', 
                '创业板指': 'sz399006'
            }
            
            result = {}
            for name, code in indices.items():
                try:
                    row = df[df['代码'] == code]
                    if not row.empty:
                        r = row.iloc[0]
                        result[name] = {
                            'close': round(float(r['最新价']), 2),
                            'change': round(float(r['涨跌幅']), 2),
                            'change_amount': round(float(r['涨跌额']), 2),
                            'volume': int(float(r['成交量']) / 100000000),  # 亿
                            'open': round(float(r['今开']), 2),
                            'high': round(float(r['最高']), 2),
                            'low': round(float(r['最低']), 2),
                            'prev_close': round(float(r['昨收']), 2)
                        }
                except Exception as e:
                    print(f"  获取{name}失败: {e}")
                    continue
            
            self.report['market_overview'] = result
            return result
        except Exception as e:
            print(f"大盘数据获取失败: {e}")
            return {}
    
    def get_hot_sectors(self):
        """热门板块资金流向"""
        try:
            # 使用行业资金流向
            df = ak.stock_sector_fund_flow()
            if not df.empty:
                # 取净流入前10
                top10 = df.head(10)
                sectors = []
                for _, row in top10.iterrows():
                    sectors.append({
                        'name': row.get('名称', ''),
                        'change': row.get('涨跌幅', ''),
                        'net_inflow': row.get('主力净流入', '')
                    })
                self.report['hot_sectors'] = sectors
                return sectors
        except Exception as e:
            print(f"板块数据获取失败: {e}")
        return []
    
    def get_stock_detail(self, code):
        """获取个股详细信息"""
        try:
            # 基本信息
            info_df = ak.stock_individual_info_em(symbol=code)
            info = dict(zip(info_df['item'], info_df['value']))
            
            # 日线数据
            prefix = 'sh' if code.startswith('6') else 'sz'
            df = ak.stock_zh_a_daily(symbol=f"{prefix}{code}", adjust='qfq')
            
            if df.empty:
                return None
            
            latest = df.iloc[-1]
            prev = df.iloc[-2]
            change = round((latest['close'] / prev['close'] - 1) * 100, 2)
            
            # 计算均线
            ma5 = round(df['close'].tail(5).mean(), 2) if len(df) >= 5 else None
            ma10 = round(df['close'].tail(10).mean(), 2) if len(df) >= 10 else None
            ma20 = round(df['close'].tail(20).mean(), 2) if len(df) >= 20 else None
            
            return {
                'code': code,
                'name': info.get('股票简称', code),
                'close': round(latest['close'], 2),
                'change': change,
                'volume': int(latest['volume']),
                'turnover': round(latest['volume'] / info.get('总股本', 1) * 100, 2),
                'ma5': ma5,
                'ma10': ma10,
                'ma20': ma20,
                'market_cap': info.get('总市值', ''),
                'pe': info.get('市盈率', ''),
                'industry': info.get('行业', '')
            }
        except Exception as e:
            print(f"获取{code}详情失败: {e}")
            return None
    
    def get_dragon_list(self, top_n=10):
        """龙虎榜数据"""
        try:
            df = ak.stock_lhb_detail_em()
            if df.empty:
                return []
            
            results = []
            for _, row in df.head(top_n).iterrows():
                results.append({
                    'code': row.get('代码', ''),
                    'name': row.get('名称', ''),
                    'close': row.get('收盘价', ''),
                    'change': row.get('涨跌幅', ''),
                    'turnover': row.get('成交额', ''),
                    'interpretation': row.get('解读', '')
                })
            
            self.report['dragon_list'] = results
            return results
        except Exception as e:
            print(f"龙虎榜获取失败: {e}")
            return []
    
    def get_zt_pool(self):
        """涨停池"""
        try:
            df = ak.stock_zt_pool_em()
            if not df.empty:
                self.report['zt_pool'] = df.to_dict('records')
                return len(df)
        except Exception as e:
            print(f"涨停池获取失败: {e}")
        return 0
    
    def get_dt_pool(self):
        """跌停池"""
        try:
            df = ak.stock_zt_pool_dtgc_em()
            if not df.empty:
                self.report['dt_pool'] = df.to_dict('records')
                return len(df)
        except Exception as e:
            print(f"跌停池获取失败: {e}")
        return 0
    
    def analyze_watch_list(self, watch_list):
        """分析自选股列表"""
        results = []
        for code in watch_list:
            print(f"  分析 {code}...")
            detail = self.get_stock_detail(code)
            if detail:
                results.append(detail)
        self.report['watch_list'] = results
        return results
    
    def generate_report(self):
        """生成复盘报告"""
        lines = [
            "=" * 60,
            f"📊 A股每日复盘报告 - {self.report['timestamp']}",
            "=" * 60,
            ""
        ]
        
        # 大盘概览
        if self.report['market_overview']:
            lines.append("【大盘概览】")
            for name, data in self.report['market_overview'].items():
                emoji = "🟢" if data['change'] > 0 else "🔴"
                lines.append(f"  {emoji} {name}: {data['close']} ({data['change']:+}%)")
            lines.append("")
        
        # 涨跌停统计
        zt_count = len(self.report['zt_pool'])
        dt_count = len(self.report['dt_pool'])
        lines.append(f"【市场情绪】涨停 {zt_count} 只 / 跌停 {dt_count} 只")
        lines.append("")
        
        # 热门板块
        if self.report['hot_sectors']:
            lines.append("【热门板块 TOP5】")
            for i, sector in enumerate(self.report['hot_sectors'][:5], 1):
                lines.append(f"  {i}. {sector['name']}: {sector['change']}%")
            lines.append("")
        
        # 龙虎榜
        if self.report['dragon_list']:
            lines.append("【龙虎榜精选】")
            for item in self.report['dragon_list'][:5]:
                lines.append(f"  🔥 {item['code']} {item['name']}: {item['change']}%")
                if item['interpretation']:
                    lines.append(f"     📌 {item['interpretation']}")
            lines.append("")
        
        # 自选股
        if self.report['watch_list']:
            lines.append("【自选股监控】")
            for stock in self.report['watch_list']:
                emoji = "🚀" if stock['change'] > 5 else "📉" if stock['change'] < -5 else "➡️"
                lines.append(f"  {emoji} {stock['code']} {stock['name']}: {stock['close']} ({stock['change']:+}%)")
                lines.append(f"     MA5:{stock['ma5']} MA10:{stock['ma10']} MA20:{stock['ma20']}")
            lines.append("")
        
        # AI解读
        lines.append("【AI复盘】")
        lines.append(self._ai_analysis())
        lines.append("")
        
        lines.append("=" * 60)
        lines.append("数据来源：AKShare | 生成时间：{}".format(self.report['timestamp']))
        
        return "\n".join(lines)
    
    def _ai_analysis(self):
        """AI分析总结"""
        insights = []
        
        # 大盘分析
        market = self.report['market_overview']
        if market:
            sh_change = market.get('上证指数', {}).get('change', 0)
            if sh_change > 1:
                insights.append("大盘强势，做多情绪浓厚，可关注领涨板块。")
            elif sh_change < -1:
                insights.append("大盘走弱，注意风险控制，关注防御性板块。")
            else:
                insights.append("大盘震荡，结构性行情为主，精选个股。")
        
        # 涨跌停分析
        zt = len(self.report['zt_pool'])
        dt = len(self.report['dt_pool'])
        if zt > 50 and dt < 10:
            insights.append("涨停家数多，市场情绪积极，可积极参与。")
        elif dt > 20:
            insights.append("跌停家数较多，市场情绪谨慎，控制仓位。")
        
        # 龙虎榜分析
        if self.report['dragon_list']:
            insights.append("龙虎榜显示机构/游资活跃，关注资金流入方向。")
        
        return "\n  ".join(insights) if insights else "市场平稳，建议观望。"
    
    def save_report(self):
        """保存报告到文件"""
        date_str = datetime.now().strftime("%Y%m%d")
        
        # 保存文本报告
        report_text = self.generate_report()
        text_file = f'/tmp/daily_report_{date_str}.txt'
        with open(text_file, 'w', encoding='utf-8') as f:
            f.write(report_text)
        
        # 保存JSON数据
        json_file = f'/tmp/daily_data_{date_str}.json'
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(self.report, f, ensure_ascii=False, indent=2)
        
        return text_file, json_file


def main():
    """主函数 - 每日复盘"""
    print("🔍 开始每日复盘分析...")
    print(f"时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    analyzer = StockAnalyzer()
    
    # 1. 大盘概览
    print("1️⃣ 获取大盘数据...")
    analyzer.get_market_overview()
    
    # 2. 热门板块
    print("2️⃣ 获取热门板块...")
    analyzer.get_hot_sectors()
    
    # 3. 涨跌停
    print("3️⃣ 获取涨跌停数据...")
    analyzer.get_zt_pool()
    analyzer.get_dt_pool()
    
    # 4. 龙虎榜
    print("4️⃣ 获取龙虎榜...")
    analyzer.get_dragon_list(10)
    
    # 5. 自选股（主人可修改）
    print("5️⃣ 分析自选股...")
    watch_list = ['600498', '600519', '000858', '600986', '300750']
    analyzer.analyze_watch_list(watch_list)
    
    # 生成并保存报告
    print("\n📄 生成报告...")
    text_file, json_file = analyzer.save_report()
    
    # 打印报告
    report = analyzer.generate_report()
    print("\n" + report)
    
    print(f"\n✅ 报告已保存:")
    print(f"  文本: {text_file}")
    print(f"  数据: {json_file}")
    
    return analyzer.report


if __name__ == "__main__":
    main()
