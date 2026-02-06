#!/usr/bin/env python3
"""
A股智能分析系统 - 架构师版·轻量化
功能：涨停股分析 + 自选股名称智能匹配
日期：2026-02-03
规范：单标的≤12项数据，极简低token设计
"""

import akshare as ak
import pandas as pd
from datetime import datetime

class AShareAnalyzer:
    """A股智能分析系统"""
    
    def __init__(self, date_str='2026-02-03'):
        self.date_str = date_str
        self.date_fmt = date_str.replace('-', '')
        
    # ============ 一、智能数据采集层 ============
    
    def get_zt_data(self):
        """采集涨停股核心数据（≤12项/标的）"""
        print(f"📊 采集{self.date_str}涨停股数据...")
        try:
            df = ak.stock_zt_pool_em()
            if df.empty:
                return pd.DataFrame()
            
            # 标准化核心字段
            result = []
            for _, row in df.iterrows():
                result.append({
                    '名称': row.get('名称', ''),
                    '最新价': round(float(row.get('最新价', 0)), 2),
                    '涨跌幅': round(float(row.get('涨跌幅', 0)), 2),
                    '封单金额': self._format_amount(row.get('封单资金', 0)),
                    '连板数': int(row.get('连板数', 1)),
                    '换手率': round(float(row.get('换手率', 0)), 2),
                    '成交额': self._format_amount(row.get('成交额', 0)),
                    '主力净流入': self._format_amount(row.get('主力净流入', 0)),
                    '核心概念': row.get('所属行业', '其他')[:8],  # 极简概念
                    '涨停原因': self._simplify_reason(row.get('涨停原因', ''))
                })
            
            return pd.DataFrame(result)
        except Exception as e:
            print(f"❌ 涨停数据采集失败: {e}")
            return pd.DataFrame()
    
    def get_watchlist_data(self, names):
        """
        自选股名称智能匹配采集
        输入：股票名称列表
        输出：自动匹配代码+核心数据
        """
        print(f"🔍 智能匹配自选股: {', '.join(names)}")
        
        # 获取全市场股票映射表
        try:
            stock_df = ak.stock_info_a_code_name()
            name_to_code = dict(zip(stock_df['name'], stock_df['code']))
        except:
            name_to_code = {}
        
        result = []
        for name in names:
            code = name_to_code.get(name, '')
            if not code:
                result.append({
                    '名称': name,
                    '代码': '未匹配',
                    '最新价': '-',
                    '涨跌幅': '-',
                    '成交额': '-',
                    '换手率': '-',
                    '主力净流入': '-',
                    '核心概念': '-',
                    '5日均量': '-',
                    '量能异动': '-'
                })
                continue
            
            # 采集核心数据（≤12项）
            try:
                prefix = 'sh' if code.startswith('6') else 'sz'
                df = ak.stock_zh_a_daily(symbol=f"{prefix}{code}", adjust='qfq')
                
                if len(df) < 5:
                    continue
                
                latest = df.iloc[-1]
                prev = df.iloc[-2] if len(df) > 1 else latest
                
                # 计算5日均量
                vol_5d = df['volume'].tail(5).mean()
                vol_today = latest['volume']
                vol_abnormal = "量能异动" if vol_today > vol_5d * 1.5 else "无量能异动"
                
                # 获取行业概念
                try:
                    info = ak.stock_individual_info_em(symbol=code)
                    industry = info[info['item'] == '行业']['value'].values[0] if len(info) > 0 else '其他'
                    industry = industry[:8]  # 极简
                except:
                    industry = '其他'
                
                change = round((latest['close'] / prev['close'] - 1) * 100, 2)
                
                result.append({
                    '名称': name,
                    '代码': code,
                    '最新价': round(latest['close'], 2),
                    '涨跌幅': change,
                    '成交额': self._format_amount(latest['volume'] * latest['close']),
                    '换手率': round(float(latest['volume']) / 10000, 2),  # 简化
                    '主力净流入': '计算中...',  # 简化
                    '核心概念': industry,
                    '5日均量': self._format_amount(vol_5d * latest['close']),
                    '量能异动': vol_abnormal
                })
            except Exception as e:
                result.append({
                    '名称': name,
                    '代码': code,
                    '最新价': '获取失败',
                    '涨跌幅': '-',
                    '成交额': '-',
                    '换手率': '-',
                    '主力净流入': '-',
                    '核心概念': '-',
                    '5日均量': '-',
                    '量能异动': '-'
                })
        
        return pd.DataFrame(result)
    
    def _format_amount(self, val):
        """格式化金额（极简）"""
        try:
            val = float(val)
            if val >= 1e8:
                return f"{val/1e8:.1f}亿"
            elif val >= 1e4:
                return f"{val/1e4:.0f}万"
            else:
                return f"{val:.0f}"
        except:
            return "-"
    
    def _simplify_reason(self, reason):
        """涨停原因极简（≤10字）"""
        if not reason or pd.isna(reason):
            return "资金推动"
        
        # 关键词映射
        keywords = {
            '芯片': '芯片',
            '半导体': '芯片',
            'AI': 'AI',
            '人工智能': 'AI',
            '新能源': '新能源',
            '光伏': '光伏',
            '锂电池': '锂电',
            '华为': '华为链',
            '机器人': '机器人',
            '算力': '算力',
            '数据': '数据要素'
        }
        
        reason_str = str(reason)
        for key, val in keywords.items():
            if key in reason_str:
                return val
        
        return reason_str[:10] if len(reason_str) > 10 else reason_str
    
    # ============ 二、核心分析层 ============
    
    def analyze_zt_tier(self, df):
        """涨停天梯榜（按连板数排序）"""
        if df.empty:
            return pd.DataFrame()
        
        # 按连板数降序，封单金额降序
        df_sorted = df.sort_values(['连板数', '封单金额'], ascending=[False, False])
        
        return df_sorted[['名称', '连板数', '封单金额', '核心概念']].head(15)
    
    def analyze_concept_distribution(self, df):
        """涨停股概念分布TOP5"""
        if df.empty:
            return pd.DataFrame()
        
        concept_counts = df['核心概念'].value_counts().head(5)
        return pd.DataFrame({
            '概念': concept_counts.index,
            '涨停家数': concept_counts.values
        })
    
    def analyze_capital_flow(self, df):
        """涨停股资金特征"""
        if df.empty:
            return {}, []
        
        # 主力净流入均值
        avg_inflow = df[df['主力净流入'] != '-']['主力净流入'].apply(
            lambda x: float(x.replace('亿', '').replace('万', '')) * (1e8 if '亿' in str(x) else 1e4)
        ).mean()
        
        # TOP5资金净流入
        df['主力净流入数值'] = df['主力净流入'].apply(
            lambda x: float(x.replace('亿', '').replace('万', '')) * (1e8 if '亿' in str(x) else 1e4) if x != '-' else 0
        )
        top5 = df.nlargest(5, '主力净流入数值')[['名称', '主力净流入', '核心概念']]
        
        return avg_inflow, top5
    
    def generate_watchlist_cards(self, df):
        """生成自选股分析卡片"""
        cards = []
        for _, row in df.iterrows():
            card = f"""
### 📋 {row['名称']}
| 维度 | 数据 | 解读 |
|------|------|------|
| **当日表现** | 收{row['最新价']} ({row['涨跌幅']}%) | 成交{row['成交额']}，{row['量能异动']} |
| **核心概念** | {row['核心概念']} | 概念热度关联涨停股分析 |
| **资金行为** | {row['主力净流入']} | {'主力净流入' if row['主力净流入'] != '-' and '亿' in str(row['主力净流入']) else '主力净流出'} |
"""
            cards.append(card)
        return '\n'.join(cards)
    
    # ============ 三、标准化输出 ============
    
    def generate_report(self, watchlist_names):
        """生成完整分析报告"""
        # 采集数据
        zt_df = self.get_zt_data()
        watch_df = self.get_watchlist_data(watchlist_names)
        
        report = []
        report.append(f"# 📊 A股智能分析报告 ({self.date_str})")
        report.append("\n---\n")
        
        # 1. 涨停股核心数据表
        if not zt_df.empty:
            report.append("## 一、涨停股核心数据\n")
            report.append(zt_df.to_markdown(index=False))
            report.append("\n")
        
        # 2. 自选股核心数据表
        if not watch_df.empty:
            report.append("## 二、自选股核心数据（名称智能匹配）\n")
            report.append(watch_df.to_markdown(index=False))
            report.append("\n")
        
        # 3. 涨停天梯榜
        if not zt_df.empty:
            tier_df = self.analyze_zt_tier(zt_df)
            report.append("## 三、涨停天梯榜\n")
            report.append("**排序规则**：连板数→封单金额\n")
            report.append(tier_df.to_markdown(index=False))
            report.append("\n")
        
        # 4. 概念分布
        if not zt_df.empty:
            concept_df = self.analyze_concept_distribution(zt_df)
            report.append("## 四、涨停股概念分布TOP5\n")
            report.append(concept_df.to_markdown(index=False))
            report.append("\n")
        
        # 5. 资金特征
        if not zt_df.empty:
            avg_flow, top5_flow = self.analyze_capital_flow(zt_df)
            report.append("## 五、涨停股资金特征\n")
            report.append(f"**主力净流入均值**：{self._format_amount(avg_flow)}\n")
            report.append("**主力净流入TOP5**：\n")
            report.append(top5_flow.to_markdown(index=False))
            report.append("\n")
        
        # 6. 自选股分析卡片
        if not watch_df.empty:
            report.append("## 六、自选股独立分析卡片\n")
            report.append(self.generate_watchlist_cards(watch_df))
        
        return '\n'.join(report)


# ============ 执行入口 ============
if __name__ == "__main__":
    analyzer = AShareAnalyzer('2026-02-03')
    
    # 基础自选股示例（仅输入名称）
    watchlist = ['浙文互联', '东阳光', '烽火通信', '贵州茅台', '比亚迪']
    
    report = analyzer.generate_report(watchlist)
    print(report)
    
    # 保存报告
    with open(f'/tmp/ashare_analysis_20260203.md', 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"\n✅ 报告已保存: /tmp/ashare_analysis_20260203.md")
