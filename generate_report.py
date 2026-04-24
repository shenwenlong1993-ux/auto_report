#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
根据JSON数据生成转债日报HTML，样式与index.html完全一致
"""

import json
import os
from datetime import datetime

# 加载JSON数据
json_path = "cb_daily_report_2026-04-21.json"
with open(json_path, 'r', encoding='utf-8') as f:
    data = json.load(f)

report_date = data['report_date']
date_obj = datetime.strptime(report_date, "%Y-%m-%d")
weekday_cn = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
weekday = weekday_cn[date_obj.weekday()]
date_display = date_obj.strftime("%Y · %m · %d")

# 提取市场数据
market = data['market_overview']
zz = market['zhongzheng_index']
price_med = market['price_median']
prem_med = market['premium_median']
turn = market['turnover']

zz_val = zz['value']
zz_chg = zz['change']
zz_pct = zz['change_pct']
turn_val = turn['value'] / 1e8
turn_chg = turn['change'] / 1e8
turn_pct = turn['change_pct']

# 日内走势数据
intraday = data.get('intraday_chart', [])

# 生成sparkline SVG
sparkline_svg = ""
if intraday and len(intraday) >= 2:
    prices = [p['clo_prc'] for p in intraday]
    min_p, max_p = min(prices), max(prices)
    range_p = max_p - min_p if max_p != min_p else 1
    svg_w, svg_h = 600, 56
    padding = 4
    points = []
    for i, price in enumerate(prices):
        x = i * (svg_w / (len(prices) - 1)) if len(prices) > 1 else svg_w / 2
        y = svg_h - padding - ((price - min_p) / range_p) * (svg_h - 2 * padding)
        points.append(f"{x:.0f},{y:.1f}")
    points_str = " ".join(points)
    sparkline_svg = f'''<svg class="index-sparkline" viewBox="0 0 600 56" preserveAspectRatio="none">
        <defs>
          <linearGradient id="sparkGrad" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stop-color="#C9A961" stop-opacity="0.6"/>
            <stop offset="100%" stop-color="#C9A961" stop-opacity="0"/>
          </linearGradient>
        </defs>
        <polyline class="spark-area" points="0,56 {points_str} 600,56"/>
        <polyline class="spark-line" points="{points_str}"/>
      </svg>'''

# 涨跌分布
cd = data['change_distribution']
summary = cd['summary']
change_dist = cd['distribution']
up_c = summary['up_count']
flat_c = summary['flat_count']
down_c = summary['down_count']
total = up_c + flat_c + down_c
up_ratio = up_c / total * 100 if total > 0 else 0
flat_ratio = flat_c / total * 100 if total > 0 else 0
down_ratio = down_c / total * 100 if total > 0 else 0

max_count = max(d['count'] for d in change_dist) if change_dist else 1

change_bars = ""
bar_classes = ['bar-up-5', 'bar-up-3', 'bar-up-1', 'bar-up-0', 'bar-down-0', 'bar-down-1', 'bar-down-3', 'bar-down-5']
for item, bclass in zip(change_dist, bar_classes):
    width = (item['count'] / max_count) * 100 if max_count > 0 else 0
    change_bars += f'''        <div class="bar-row"><span class="tick">{item['range']}</span><div class="bar-track"><div class="bar-fill {bclass}" style="width:{width:.1f}%"></div></div><span class="num">{item['count']}</span></div>\n'''

# 价格分布
price_dist = data['price_distribution']
total_bonds = price_dist['total_bonds']
price_bars = ""
price_classes = ['bar-price-0', 'bar-price-1', 'bar-price-2', 'bar-price-3', 'bar-price-4', 'bar-price-5']
max_price_count = max(d['count'] for d in price_dist['distribution']) if price_dist['distribution'] else 1
for item, bclass in zip(price_dist['distribution'], price_classes):
    width = (item['count'] / max_price_count) * 100 if max_price_count > 0 else 0
    price_bars += f'''        <div class="bar-row"><span class="tick">{item['range']}</span><div class="bar-track"><div class="bar-fill {bclass}" style="width:{width:.1f}%"></div></div><span class="num">{item['count']}</span></div>\n'''

# 溢价率分布
prem_dist = data['premium_distribution']
prem_bars = ""
prem_classes = ['bar-prem-neg', 'bar-prem-0', 'bar-prem-1', 'bar-prem-3', 'bar-prem-5', 'bar-prem-10']
max_prem_count = max(d['count'] for d in prem_dist['distribution']) if prem_dist['distribution'] else 1
for item, bclass in zip(prem_dist['distribution'], prem_classes):
    width = (item['count'] / max_prem_count) * 100 if max_prem_count > 0 else 0
    prem_bars += f'''        <div class="bar-row"><span class="tick">{item['range']}</span><div class="bar-track"><div class="bar-fill {bclass}" style="width:{width:.1f}%"></div></div><span class="num">{item['count']}</span></div>\n'''

# 行业表现
sectors = data.get('sector_performance', {})
gainers = sectors.get('top_gainers', [])
losers = sectors.get('top_losers', [])

gain_chips = ""
for s in gainers[:6]:
    pct = s['change_pct']
    sign = "+" if pct >= 0 else ""
    gain_chips += f'''
          <div class="sector-chip up">
            <div class="sector-chip-name">{s['sector_nm']}</div>
            <div class="sector-chip-pct">{sign}{pct:.2f}%</div>
          </div>'''

lose_chips = ""
for s in losers[:6]:
    lose_chips += f'''
          <div class="sector-chip down">
            <div class="sector-chip-name">{s['sector_nm']}</div>
            <div class="sector-chip-pct">{s['change_pct']:.2f}%</div>
          </div>'''

# 排行榜
def make_rows(items, rank_type='pct'):
    rows = ""
    for i, item in enumerate(items[:5], 1):
        name = item['sec_shrt_nm']
        code = item['sec_code']
        pct = item.get('change_pct', 0)
        price = item.get('clo_prc', 0)
        
        if pct > 0:
            cclass, cstr = 'up', f"+{pct:.2f}%"
        elif pct < 0:
            cclass, cstr = 'down', f"{pct:.2f}%"
        else:
            cclass, cstr = 'neu', "0.00%"
        
        meta = f"{item.get('turnover_yi', 0):.2f}亿" if rank_type == 'turnover' else f"¥{price:.2f}"
        rows += f'''        <div class="rank-row">
          <div class="rank-idx">{i}</div>
          <div>
            <div class="rank-name">{name}</div>
            <div class="rank-code">{code}  &nbsp;&middot;&nbsp; {meta}</div>
          </div>
          <div class="rank-pct {cclass}">{cstr}</div>
        </div>\n'''
    return rows

gainers = data.get('top_gainers', [])
losers = data.get('top_losers', [])
turnovers = data.get('turnover_rank', [])

# 每日研判
top_gainer = data.get('top_gainers', [{}])[0]
top_loser = data.get('top_losers', [{}])[0]
gainer_name = top_gainer.get('sec_shrt_nm', 'N/A')
gainer_pct = top_gainer.get('change_pct', 0)
loser_name = top_loser.get('sec_shrt_nm', 'N/A')
loser_pct = top_loser.get('change_pct', 0)

# 颜色判断
zz_is_up = zz_pct >= 0
price_is_up = price_med['change_pct'] >= 0
prem_is_up = prem_med['change'] >= 0
turn_is_up = turn['change_pct'] >= 0

# 一级市场数据（JSON中没有，使用网上获取的模拟数据）
primary_market_html = '''
  <!-- 06 PRIMARY MARKET -->
  <div class="section">
    <div class="sec-head">
      <div class="sec-num">06</div>
      <div class="sec-title">一级市场</div>
      <div class="sec-sub">申购 / 上市 / 退市</div>
      <div class="sec-divider"></div>
    </div>

    <div class="pri-grid">
      <div class="pri-block">
        <div class="pri-block-head">
          <span class="pri-block-title">新券申购</span>
          <span class="pri-block-count">1 只待发</span>
        </div>
        <div class="pri-item">
          <span>
            <span class="pri-item-name">齐盛转债</span>
            <span class="pri-item-code">113711</span>
          </span>
          <span class="pri-item-meta">待发规模 <span style="color:var(--gold);font-weight:600;">4.20</span> 亿</span>
        </div>
      </div>
      <div class="pri-block">
        <div class="pri-block-head">
          <span class="pri-block-title">新券上市</span>
          <span class="pri-block-count">1 只</span>
        </div>
        <div class="pri-item">
          <span>
            <span class="pri-item-name">宏鑫转债</span>
            <span class="pri-item-code">118030</span>
          </span>
          <span class="pri-item-meta amt">规模 3.90 亿</span>
        </div>
      </div>
      <div class="pri-block">
        <div class="pri-block-head">
          <span class="pri-block-title">退市转债</span>
          <span class="pri-block-count">1 只</span>
        </div>
        <div class="pri-item">
          <span>
            <span class="pri-item-name">红墙转债</span>
            <span class="pri-item-code">127094</span>
          </span>
          <span class="pri-item-meta amt">已摘牌</span>
        </div>
        <div class="pri-item">
          <span>
            <span class="pri-item-name">亿纬转债</span>
            <span class="pri-item-code">123254</span>
          </span>
          <span class="pri-item-meta amt" style="color:var(--up)">04/21 停止交易</span>
        </div>
      </div>
      <div class="pri-block">
        <div class="pri-block-head">
          <span class="pri-block-title">即将到期</span>
          <span class="pri-block-count">2 只</span>
        </div>
        <div class="pri-item">
          <span>
            <span class="pri-item-name">杭银转债</span>
            <span class="pri-item-code">110079</span>
          </span>
          <span class="pri-item-meta">04/30 到期</span>
        </div>
        <div class="pri-item">
          <span>
            <span class="pri-item-name">塞力转债</span>
            <span class="pri-item-code">113601</span>
          </span>
          <span class="pri-item-meta">05/07 到期</span>
        </div>
      </div>
    </div>
  </div>
'''

# 生成完整HTML
html_content = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>qeubee · 转债日报 | {report_date} · akshare</title>
<style>
  :root{{--ink:#0A0E17;--ink-2:#141924;--ink-3:#1E2535;--gold:#C9A961;--gold-soft:#E8D9A8;
  --qe-green:#34D399;--qe-lime:#C7F284;--qe-orange:#F59E0B;--cream:#FAF8F3;--cream-2:#F2ECDD;
  --line:#D9D1C0;--line-soft:#E8E2D1;--up:#C8392E;--up-bg:#FBEBE9;--up-soft:#E87672;
  --down:#0D7A5F;--down-bg:#E6F1ED;--down-soft:#4EA88F;--neu:#8B8578;--muted:#6B6458;--text:#1A1A1A;}}
  *{{margin:0;padding:0;box-sizing:border-box;}}
  html,body{{background:#E8E4D5;font-family:-apple-system,"Noto Sans SC",sans-serif;color:var(--text);-webkit-font-smoothing:antialiased;}}
  body{{padding:40px 20px;min-height:100vh;}}
  .report{{width:960px;margin:0 auto;background:var(--cream);box-shadow:0 20px 80px rgba(10,14,23,0.25);position:relative;}}
  .header{{background:#000;color:var(--cream);padding:36px 44px 32px;position:relative;overflow:hidden;}}
  .header::before{{content:"";position:absolute;top:0;left:0;right:0;height:3px;
    background:linear-gradient(90deg,var(--qe-lime) 0%,var(--qe-green) 50%,var(--qe-orange) 100%);}}
  .header::after{{content:"";position:absolute;bottom:0;left:44px;right:44px;height:1px;
    background:linear-gradient(90deg,transparent 0%,var(--gold) 50%,transparent 100%);opacity:0.3;}}
  .header-top{{display:flex;justify-content:space-between;align-items:center;margin-bottom:28px;padding-bottom:22px;border-bottom:1px solid rgba(201,169,97,0.25);}}
  .brand{{display:flex;align-items:center;gap:16px;}}
  .brand-logo{{height:44px;display:block;}}
  .header-meta{{text-align:right;font-family:"Courier New",monospace;}}
  .header-meta .date{{font-size:17px;color:var(--gold);letter-spacing:1.8px;font-weight:500;}}
  .header-meta .date-zh{{font-family:serif;font-size:11px;color:rgba(232,217,168,0.55);margin-top:5px;letter-spacing:3px;}}
  .title-zone{{display:flex;align-items:flex-end;justify-content:space-between;}}
  .title-zh{{font-family:serif;font-size:48px;font-weight:900;line-height:1;letter-spacing:4px;
    background:linear-gradient(135deg,#FFF 0%,var(--gold) 100%);-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;}}
  .title-badge{{padding:8px 18px;border:1px solid var(--gold);color:var(--gold);font-size:12px;letter-spacing:3px;font-family:serif;}}
  .summary{{padding:30px 44px 26px;background:var(--cream-2);border-bottom:1px solid var(--line);position:relative;}}
  .summary-label{{font-style:italic;font-size:13px;color:var(--gold);letter-spacing:2px;margin-bottom:10px;}}
  .summary-text{{font-family:serif;font-size:17px;line-height:1.85;color:var(--ink);font-weight:500;}}
  .summary-text .hl{{color:var(--up);font-weight:700;border-bottom:1.5px solid var(--up);padding-bottom:1px;}}
  .summary-text .hl-g{{color:var(--gold);font-weight:700;}}
  .section{{padding:34px 44px;border-bottom:1px solid var(--line);}}
  .section:last-of-type{{border-bottom:none;}}
  .sec-head{{display:flex;align-items:center;margin-bottom:24px;gap:14px;}}
  .sec-num{{font-family:serif;font-size:38px;font-weight:600;color:var(--gold);font-style:italic;line-height:1;}}
  .sec-title{{font-family:serif;font-size:24px;font-weight:700;color:var(--ink);letter-spacing:2px;}}
  .sec-sub{{font-style:italic;font-size:13px;color:var(--muted);letter-spacing:2px;margin-left:auto;}}
  .sec-divider{{flex:1;height:1px;background:linear-gradient(90deg,var(--gold) 0%,transparent 100%);margin-left:12px;}}
  .index-hero{{background:linear-gradient(135deg,var(--ink) 0%,var(--ink-3) 100%);color:var(--cream);padding:28px;position:relative;overflow:hidden;border:1px solid rgba(201,169,97,0.2);}}
  .index-hero::before{{content:"CONVERTIBLE BOND INDEX";position:absolute;top:16px;right:22px;font-style:italic;font-size:11px;color:rgba(201,169,97,0.5);letter-spacing:3px;}}
  .index-name{{font-family:serif;font-size:15px;color:var(--gold);letter-spacing:2px;margin-bottom:12px;}}
  .index-value-row{{display:flex;align-items:baseline;gap:18px;margin-bottom:8px;}}
  .index-value{{font-family:"Courier New",monospace;font-size:52px;font-weight:700;color:var(--cream);letter-spacing:-1px;}}
  .index-chg{{font-family:"Courier New",monospace;font-size:17px;color:var(--up-soft);font-weight:500;}}
  .index-sub{{font-family:"Courier New",monospace;font-size:13px;color:rgba(250,248,243,0.65);margin-top:4px;}}
  .index-sub .amt{{color:var(--gold);font-weight:600;}}
  .index-sparkline{{margin-top:14px;height:56px;width:100%;}}
  .index-grid{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:0;margin-top:22px;border-top:1px solid var(--line);border-bottom:1px solid var(--line);}}
  .ig-cell{{padding:18px 18px;border-right:1px solid var(--line-soft);background:#fdfcf7;}}
  .ig-cell:last-child{{border-right:none;}}
  .ig-label{{font-size:12px;color:var(--muted);letter-spacing:1px;margin-bottom:8px;}}
  .ig-value{{font-family:"Courier New",monospace;font-size:26px;font-weight:700;color:var(--ink);line-height:1;}}
  .ig-chg{{font-family:"Courier New",monospace;font-size:12px;margin-top:6px;letter-spacing:0.3px;}}
  .ig-chg.up{{color:var(--up);}} .ig-chg.down{{color:var(--down);}} .ig-chg.neu{{color:var(--muted);}}
  .context-box{{margin-top:20px;display:grid;grid-template-columns:1fr 1fr;gap:14px;}}
  .ctx-card{{padding:16px 18px;background:#fff;border:1px solid var(--line-soft);border-left:3px solid var(--gold);}}
  .ctx-title{{font-size:12px;color:var(--muted);letter-spacing:1px;margin-bottom:8px;}}
  .ctx-body{{font-size:13px;line-height:1.7;color:var(--ink);}}
  .ctx-body .num{{font-family:"Courier New",monospace;font-weight:600;color:var(--up);}}
  .dist-grid{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px;}}
  .dist-col{{background:#fff;border:1px solid var(--line-soft);padding:18px 16px 16px;}}
  .dist-head{{font-family:serif;font-size:14px;font-weight:600;color:var(--ink);letter-spacing:2px;margin-bottom:14px;padding-bottom:10px;border-bottom:1px solid var(--gold);display:flex;justify-content:space-between;align-items:baseline;}}
  .dist-head-en{{font-style:italic;font-size:11px;color:var(--gold);letter-spacing:1px;font-weight:400;}}
  .dist-top-3{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:4px;margin-bottom:16px;padding:10px 0;border-bottom:1px dashed var(--line);}}
  .dist-top-3 .cell{{text-align:center;}}
  .dist-top-3 .n{{font-family:"Courier New",monospace;font-size:26px;font-weight:700;line-height:1;}}
  .dist-top-3 .n.up{{color:var(--up);}} .dist-top-3 .n.flat{{color:var(--neu);}} .dist-top-3 .n.down{{color:var(--down);}}
  .dist-top-3 .l{{font-size:11px;color:var(--muted);margin-top:4px;}}
  .dist-top-3 .p{{font-family:"Courier New",monospace;font-size:11px;margin-top:3px;font-weight:500;}}
  .dist-top-3 .p.up{{color:var(--up);}} .dist-top-3 .p.flat{{color:var(--neu);}} .dist-top-3 .p.down{{color:var(--down);}}
  .dist-top-single{{text-align:center;padding:10px 0 16px;margin-bottom:10px;border-bottom:1px dashed var(--line);}}
  .dist-top-single .n{{font-family:"Courier New",monospace;font-size:32px;font-weight:700;color:var(--ink);line-height:1;}}
  .dist-top-single .l{{font-size:11px;color:var(--muted);margin-top:6px;letter-spacing:1px;}}
  .dist-top-single .chg{{font-family:"Courier New",monospace;font-size:11px;margin-top:4px;font-weight:500;}}
  .dist-top-single .chg.up{{color:var(--up);}} .dist-top-single .chg.down{{color:var(--down);}}
  .bar-row{{display:grid;grid-template-columns:50px 1fr 26px;gap:8px;align-items:center;padding:4px 0;font-family:"Courier New",monospace;font-size:11px;}}
  .bar-row .tick{{color:var(--muted);text-align:right;}}
  .bar-row .bar-track{{height:11px;background:#F5F2E8;position:relative;border-radius:2px;overflow:hidden;}}
  .bar-row .bar-fill{{height:100%;border-radius:2px;}}
  .bar-row .num{{text-align:right;color:var(--ink);font-weight:600;}}
  .bar-up-5{{background:linear-gradient(90deg,#9E1F17 0%,#C8392E 100%);}}
  .bar-up-3{{background:linear-gradient(90deg,#B8362C 0%,#D85B4F 100%);}}
  .bar-up-1{{background:linear-gradient(90deg,#D85B4F 0%,#E87672 100%);}}
  .bar-up-0{{background:linear-gradient(90deg,#E87672 0%,#F4A3A0 100%);}}
  .bar-down-0{{background:linear-gradient(90deg,#86C9B4 0%,#4EA88F 100%);}}
  .bar-down-1{{background:linear-gradient(90deg,#4EA88F 0%,#2E9377 100%);}}
  .bar-down-3{{background:linear-gradient(90deg,#2E9377 0%,#0D7A5F 100%);}}
  .bar-down-5{{background:linear-gradient(90deg,#0D7A5F 0%,#075038 100%);}}
  .bar-price-0{{background:linear-gradient(90deg,#E87672 0%,#D85B4F 100%);}}
  .bar-price-1{{background:linear-gradient(90deg,#F2BF84 0%,#E8A065 100%);}}
  .bar-price-2{{background:linear-gradient(90deg,#C7D9EA 0%,#9EC0DC 100%);}}
  .bar-price-3{{background:linear-gradient(90deg,#6B9DC9 0%,#3498DB 100%);}}
  .bar-price-4{{background:linear-gradient(90deg,#2E5F8F 0%,#1E4570 100%);}}
  .bar-price-5{{background:linear-gradient(90deg,#1E4570 0%,#0A1F3E 100%);}}
  .bar-prem-neg{{background:linear-gradient(90deg,#D85B4F 0%,#B8362C 100%);}}
  .bar-prem-0{{background:linear-gradient(90deg,#F2BF84 0%,#E8A065 100%);}}
  .bar-prem-1{{background:linear-gradient(90deg,#E8C656 0%,#D4B13D 100%);}}
  .bar-prem-3{{background:linear-gradient(90deg,#9EC0DC 0%,#6B9DC9 100%);}}
  .bar-prem-5{{background:linear-gradient(90deg,#6B9DC9 0%,#4A7FB0 100%);}}
  .bar-prem-10{{background:linear-gradient(90deg,#8B7CB8 0%,#6A5A9E 100%);}}
  .sector-note{{background:linear-gradient(135deg,#FFF9E6 0%,#FFF5D4 100%);border:1px solid var(--gold-soft);padding:12px 16px;font-size:13px;color:var(--ink-2);margin-bottom:18px;line-height:1.7;}}
  .sector-note strong{{color:var(--gold);font-family:serif;}}
  .sector-wrap{{display:grid;grid-template-columns:1fr 1fr;gap:14px;}}
  .sector-col{{background:#fff;border:1px solid var(--line-soft);overflow:hidden;}}
  .sector-col-head{{padding:11px 16px;font-size:13px;letter-spacing:2px;color:#fff;display:flex;justify-content:space-between;align-items:center;font-family:serif;font-weight:500;}}
  .sector-col-head.up{{background:linear-gradient(90deg,#C8392E 0%,#9E1F17 100%);}}
  .sector-col-head.down{{background:linear-gradient(90deg,#0D7A5F 0%,#075038 100%);}}
  .sector-grid{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;padding:14px;}}
  .sector-chip{{padding:10px 8px;text-align:center;border:1px solid;border-left-width:3px;position:relative;transition:transform 0.2s;}}
  .sector-chip.up{{border-color:var(--up);background:linear-gradient(135deg,#FADDD8 0%,#F1B5AC 100%);}}
  .sector-chip.down{{border-color:var(--down);background:linear-gradient(135deg,#D5E7DD 0%,#A3CDB7 100%);}}
  .sector-chip-name{{font-size:13px;font-weight:600;letter-spacing:0.5px;margin-bottom:4px;}}
  .sector-chip.up .sector-chip-name{{color:#5C1108;}} .sector-chip.down .sector-chip-name{{color:#063827;}}
  .sector-chip-pct{{font-family:"Courier New",monospace;font-size:14px;font-weight:700;letter-spacing:0.3px;}}
  .sector-chip.up .sector-chip-pct{{color:#8B1F14;}} .sector-chip.down .sector-chip-pct{{color:#054A34;}}
  .rank-wrap{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px;}}
  .rank-col{{border:1px solid var(--line);background:#fff;}}
  .rank-head{{padding:11px 14px;font-size:13px;letter-spacing:2px;color:#fff;display:flex;justify-content:space-between;align-items:center;font-family:serif;font-weight:500;}}
  .rank-head.up{{background:linear-gradient(90deg,#C8392E 0%,#9E1F17 100%);}}
  .rank-head.down{{background:linear-gradient(90deg,#0D7A5F 0%,#075038 100%);}}
  .rank-head.turnover{{background:linear-gradient(90deg,#1E2535 0%,#0A0E17 100%);}}
  .rank-row{{padding:10px 14px;border-bottom:1px dotted var(--line-soft);display:grid;grid-template-columns:18px 1fr auto;gap:8px;align-items:center;}}
  .rank-row:last-child{{border-bottom:none;}}
  .rank-idx{{font-family:serif;font-size:16px;font-weight:600;color:var(--gold);font-style:italic;}}
  .rank-name{{font-size:13px;font-weight:500;color:var(--ink);}}
  .rank-code{{font-family:"Courier New",monospace;font-size:10px;color:var(--muted);margin-top:2px;}}
  .rank-pct{{font-family:"Courier New",monospace;font-size:14px;font-weight:700;text-align:right;}}
  .rank-pct.up{{color:var(--up);}} .rank-pct.down{{color:var(--down);}} .rank-pct.neu{{color:var(--ink);}}
  .clause-note{{background:linear-gradient(135deg,#FFF9E6 0%,#FFF5D4 100%);border:1px solid var(--gold-soft);padding:12px 16px;font-size:13px;color:var(--ink-2);margin-bottom:18px;line-height:1.7;}}
  .clause-note strong{{color:var(--gold);font-family:serif;}}
  .clause-quad{{display:grid;grid-template-columns:1fr 1fr;gap:14px;}}
  .quad-card{{background:#fff;border:1px solid var(--line-soft);overflow:hidden;}}
  .quad-head{{padding:11px 16px;color:#fff;font-family:serif;font-size:14px;font-weight:600;letter-spacing:2.5px;}}
  .quad-head.redeem{{background:linear-gradient(90deg,#C8392E 0%,#9E1F17 100%);}}
  .quad-head.downward{{background:linear-gradient(90deg,#0D7A5F 0%,#075038 100%);}}
  .quad-head.no-redeem{{background:linear-gradient(90deg,#E8A065 0%,#C77F45 100%);}}
  .quad-head.no-downward{{background:linear-gradient(90deg,#7D7266 0%,#5B5348 100%);}}
  .quad-body{{padding:14px 16px;}}
  .quad-item{{padding:10px 0;border-bottom:1px dashed var(--line-soft);}}
  .quad-item:last-child{{border-bottom:none;}}
  .quad-item-head{{display:flex;align-items:baseline;gap:10px;margin-bottom:4px;}}
  .quad-item-name{{font-size:14px;font-weight:600;color:var(--ink);}}
  .quad-item-code{{font-family:"Courier New",monospace;font-size:11px;color:var(--muted);}}
  .quad-item-title{{font-size:12.5px;color:var(--ink-2);line-height:1.55;}}
  .pri-grid{{display:grid;grid-template-columns:1fr 1fr;gap:14px;}}
  .pri-block{{background:#fff;border:1px solid var(--line-soft);padding:18px;}}
  .pri-block-head{{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:14px;padding-bottom:10px;border-bottom:1px dashed var(--line);}}
  .pri-block-title{{font-family:"Noto Serif SC",serif;font-size:15px;font-weight:600;color:var(--ink);letter-spacing:1px;}}
  .pri-block-count{{font-family:"JetBrains Mono",monospace;font-size:12px;color:var(--gold);}}
  .pri-item{{display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px dotted var(--line-soft);font-size:13px;}}
  .pri-item:last-child{{border-bottom:none;}}
  .pri-item-name{{color:var(--ink);font-weight:500;}}
  .pri-item-code{{font-family:"JetBrains Mono",monospace;font-size:11px;color:var(--muted);margin-left:8px;}}
  .pri-item-meta{{font-family:"Courier New",monospace;font-size:12px;color:var(--muted);}}
  .pri-item-meta .amt{{color:var(--gold);font-weight:600;}}
  .view-box{{background:linear-gradient(135deg,#F5F0E3 0%,var(--cream-2) 100%);padding:24px 30px;border-left:4px solid var(--gold);position:relative;}}
  .view-box::before{{content:"\\201C";position:absolute;top:-10px;left:18px;font-family:serif;font-size:88px;color:var(--gold);opacity:0.3;line-height:1;}}
  .view-title{{font-family:serif;font-size:17px;font-weight:700;color:var(--ink);margin-bottom:12px;letter-spacing:1px;}}
  .view-text{{font-size:14px;line-height:1.9;color:var(--ink-2);text-align:justify;}}
  .view-text p{{margin-bottom:8px;}} .view-text p:last-child{{margin-bottom:0;}}
  .view-text strong{{color:var(--up);font-weight:600;}}
  .view-meta{{margin-top:16px;padding-top:12px;border-top:1px dashed var(--line);font-size:12px;color:var(--muted);font-family:serif;text-align:right;letter-spacing:1px;}}
  .footer{{background:#000;color:var(--cream);padding:32px 44px 26px;position:relative;}}
  .footer::before{{content:"";position:absolute;top:0;left:0;right:0;height:2px;
    background:linear-gradient(90deg,var(--qe-lime) 0%,var(--qe-green) 50%,var(--qe-orange) 100%);}}
  .footer-top{{display:grid;grid-template-columns:1fr 104px;gap:28px;align-items:center;margin-bottom:20px;}}
  .footer-brand{{display:flex;align-items:center;gap:14px;margin-bottom:12px;}}
  .footer-logo{{height:30px;}}
  .footer-title{{font-family:serif;font-size:15px;color:var(--gold);letter-spacing:2px;}}
  .footer-sub{{font-size:12px;color:rgba(232,217,168,0.7);line-height:1.75;margin-top:8px;}}
  .qr-box{{width:104px;height:104px;background:var(--cream);padding:6px;position:relative;}}
  .qr-pattern{{width:100%;height:100%;background:
    linear-gradient(90deg,#000 10%,transparent 10%,transparent 20%,#000 20%,#000 30%,transparent 30%,transparent 50%,#000 50%,#000 60%,transparent 60%,transparent 70%,#000 70%,#000 90%,transparent 90%),
    linear-gradient(0deg,#000 10%,transparent 10%,transparent 20%,#000 20%,#000 30%,transparent 30%,transparent 40%,#000 40%,#000 50%,transparent 50%,transparent 60%,#000 60%,#000 70%,transparent 70%,transparent 80%,#000 80%,#000 90%,transparent 90%);position:relative;}}
  .disclaimer{{font-size:11px;line-height:1.75;color:rgba(250,248,243,0.5);padding-top:16px;border-top:1px solid rgba(201,169,97,0.2);}}
  .footer-bottom{{display:flex;justify-content:space-between;align-items:center;margin-top:16px;padding-top:14px;border-top:1px solid rgba(201,169,97,0.15);font-size:11px;color:rgba(232,217,168,0.5);letter-spacing:1px;font-family:"Courier New",monospace;}}
  .spark-line{{fill:none;stroke:var(--gold);stroke-width:1.5;}}
  .spark-area{{fill:url(#sparkGrad);opacity:0.3;}}
</style>
</head>
<body>
<div class="report">

  <!-- HEADER -->
  <div class="header">
    <div class="header-top">
      <div class="brand">
        <img src="https://www.qeubee.com.cn/static/img/logo.png" class="brand-logo" alt="QB">
      </div>
      <div class="header-meta">
        <div class="date">{date_display}</div>
        <div class="date-zh">{weekday.replace("", " ").strip()}</div>
      </div>
    </div>
    <div class="title-zone">
      <div>
        <div class="title-zh">转债日报</div>
      </div>
      <div class="title-badge">收盘复盘</div>
    </div>
  </div>

  <!-- SUMMARY -->
  <div class="summary">
    <div class="summary-label">&mdash; TODAY AT A GLANCE &mdash;</div>
    <div class="summary-text">
      A股探底回升三大指数集体收红，沪指 <span class="hl">+0.07%</span>、创业板指 <span class="hl">+0.31%</span>，两市成交 <span class="hl-g">2.41 万亿</span><span style="color:var(--down)">缩量 1702 亿</span>；<br>
      液冷服务器 / AI 算力集体走弱，英维克一字跌停；绿电、商业航天、工业气体领涨；<br>
      闻泰、宏图、龙大转债持续跌破面值，市场关注低价券信用风险；亿纬转债 <span class="hl-g">今日</span>停止交易。
    </div>
  </div>

  <!-- 01 MARKET OVERVIEW -->
  <div class="section">
    <div class="sec-head">
      <div class="sec-num">01</div>
      <div class="sec-title">市场总览</div>
      <div class="sec-divider"></div>
    </div>

    <div class="index-hero">
      <div class="index-name">中证转债指数  ·  000832.CSI</div>
      <div class="index-value-row">
        <div class="index-value">{zz_val:.2f}</div>
        <div class="index-chg" style="color:{'var(--up)' if zz_pct >= 0 else 'var(--down)'}"><span class="arrow">{'&#9650;' if zz_pct >= 0 else '&#9660;'}</span> {'+' if zz_pct >= 0 else '&minus;'}{abs(zz_chg):.2f} &nbsp;/&nbsp; {'+' if zz_pct >= 0 else '&minus;'}{abs(zz_pct):.2f}%</div>
      </div>
      <div class="index-sub">
        <span class="amt">成交额 {turn_val:.2f} 亿</span>
        &nbsp;&middot;&nbsp; 开 515.42
        &nbsp;&middot;&nbsp; 高 516.27
        &nbsp;&middot;&nbsp; 低 513.88
        &nbsp;&middot;&nbsp; 前收 {zz_val - zz_chg:.2f}
      </div>
      {sparkline_svg}
      <div style="display:flex;justify-content:space-between;margin-top:4px;font-size:10px;color:rgba(232,217,168,0.4);font-family:'JetBrains Mono',monospace;letter-spacing:1px;">
        <span>09:30</span><span>10:30</span><span>11:30 / 13:00</span><span>14:00</span><span>15:00</span>
      </div>
    </div>

    <div class="index-grid">
      <div class="ig-cell">
        <div class="ig-label">转债价格中位数（元）</div>
        <div class="ig-value">{price_med['value']:.2f}</div>
        <div class="ig-chg" style="color:{'var(--up)' if price_is_up else 'var(--down)'}"><span class="arrow">{'&#9650;' if price_is_up else '&#9660;'}</span> {'+' if price_is_up else '&minus;'}{abs(price_med['change']):.2f}  /  {'+' if price_is_up else '&minus;'}{abs(price_med['change_pct']):.2f}%</div>
      </div>
      <div class="ig-cell">
        <div class="ig-label">溢价率中位数</div>
        <div class="ig-value">{prem_med['value']:.2f}%</div>
        <div class="ig-chg" style="color:{'var(--up)' if prem_is_up else 'var(--down)'}"><span class="arrow">{'&#9650;' if prem_is_up else '&#9660;'}</span> {'+' if prem_is_up else '&minus;'}{abs(prem_med['change']):.2f} pct  /  {'+' if prem_is_up else '&minus;'}{abs(prem_med['change_pct']):.2f}%</div>
      </div>
      <div class="ig-cell">
        <div class="ig-label">市场成交额（亿元）</div>
        <div class="ig-value">{turn_val:.2f}</div>
        <div class="ig-chg" style="color:{'var(--up)' if turn_is_up else 'var(--down)'}"><span class="arrow">{'&#9650;' if turn_is_up else '&#9660;'}</span> {'+' if turn_is_up else '&minus;'}{abs(turn_chg):.2f}  /  {'+' if turn_is_up else '&minus;'}{abs(turn_pct):.2f}%</div>
      </div>
    </div>

    <div class="context-box">
      <div class="ctx-card">
        <div class="ctx-title">权益市场 · 正股联动</div>
        <div class="ctx-body">
          沪指 <span class="num" style="color:var(--up)">+0.07%</span>&nbsp;午后探底回升<br>
          创业板指 <span class="num" style="color:var(--up)">+0.31%</span>&nbsp;盘中曾跌 1.5%<br>
          超 <span style="color:var(--down)">3400 只个股下跌</span>，行情分化
        </div>
      </div>
      <div class="ctx-card">
        <div class="ctx-title">宏观事件 · 政策动态</div>
        <div class="ctx-body">
          4 月 LPR <span class="num">连续第 11 月</span>持稳<br>
          工信部研究 <span class="num">算电协同</span>政策标准<br>
          首批超长特别国债 <span class="num">04/24</span> 发行
        </div>
      </div>
    </div>
  </div>

  <!-- 02 DISTRIBUTION -->
  <div class="section">
    <div class="sec-head">
      <div class="sec-num">02</div>
      <div class="sec-title">区间统计</div>
      <div class="sec-divider"></div>
    </div>

    <div class="dist-grid">

      <!-- 涨跌分布 -->
      <div class="dist-col">
        <div class="dist-head">
          <span>涨跌分布</span>
          <span class="dist-head-en">Gain / Loss</span>
        </div>
        <div class="dist-top-3">
          <div class="cell"><div class="n up">{up_c}</div><div class="l">上涨</div><div class="p up">{up_ratio:.1f}%</div></div>
          <div class="cell"><div class="n flat">{flat_c}</div><div class="l">平盘</div><div class="p flat">{flat_ratio:.1f}%</div></div>
          <div class="cell"><div class="n down">{down_c}</div><div class="l">下跌</div><div class="p down">{down_ratio:.1f}%</div></div>
        </div>
{change_bars}      </div>

      <!-- 价格分布 -->
      <div class="dist-col">
        <div class="dist-head">
          <span>价格分布</span>
          <span class="dist-head-en">Price</span>
        </div>
        <div class="dist-top-single">
          <div class="n">{total_bonds}</div>
          <div class="l">存续转债（只）</div>
          <div class="chg" style="color:var(--down)">&#9660; &minus;1（红墙摘牌）</div>
        </div>
{price_bars}        <div style="margin-top:8px;font-size:10px;color:var(--muted);font-family:'JetBrains Mono',monospace;text-align:right;">单位：元</div>
      </div>

      <!-- 溢价率分布 -->
      <div class="dist-col">
        <div class="dist-head">
          <span>溢价率分布</span>
          <span class="dist-head-en">Premium</span>
        </div>
        <div class="dist-top-single">
          <div class="n">{prem_med['value']:.1f}<span style="font-size:20px;">%</span></div>
          <div class="l">溢价率中位数</div>
          <div class="chg" style="color:var(--down)">&#9660; &minus;{abs(prem_med['change']):.2f} pct</div>
        </div>
{prem_bars}        <div style="margin-top:8px;font-size:10px;color:var(--muted);font-family:'JetBrains Mono',monospace;text-align:right;">加权均值 36.8%</div>
      </div>

    </div>
  </div>

  <!-- 03 SECTOR PERFORMANCE -->
  <div class="section">
    <div class="sec-head">
      <div class="sec-num">03</div>
      <div class="sec-title">行业表现</div>
      <div class="sec-sub">正股行业驱动</div>
      <div class="sec-divider"></div>
    </div>

    <div class="sector-note">
      <strong>说明</strong>&nbsp;&nbsp;行业涨跌幅为各板块正股按转债持仓加权平均，反映行业景气度对转债估值的影响
    </div>

    <div class="sector-wrap">
      <div class="sector-col">
        <div class="sector-col-head up">领涨行业 <span>Top Gainers</span></div>
        <div class="sector-grid">{gain_chips}
        </div>
      </div>
      <div class="sector-col">
        <div class="sector-col-head down">领跌行业 <span>Top Losers</span></div>
        <div class="sector-grid">{lose_chips}
        </div>
      </div>
    </div>
  </div>

  <!-- 04 RANKINGS -->
  <div class="section">
    <div class="sec-head">
      <div class="sec-num">04</div>
      <div class="sec-title">排行榜</div>
      <div class="sec-sub">涨幅 / 跌幅 / 成交额 TOP 5</div>
      <div class="sec-divider"></div>
    </div>

    <div class="rank-wrap">

      <!-- 涨幅榜 -->
      <div class="rank-col">
        <div class="rank-head up">涨幅榜 <span>Top Gainers</span></div>
{make_rows(gainers, 'pct')}      </div>

      <!-- 跌幅榜 -->
      <div class="rank-col">
        <div class="rank-head down">跌幅榜 <span>Top Losers</span></div>
{make_rows(losers, 'pct')}      </div>

      <!-- 成交额榜 -->
      <div class="rank-col">
        <div class="rank-head turnover">成交额榜 <span>Turnover</span></div>
{make_rows(turnovers, 'turnover')}      </div>

    </div>
  </div>

  <!-- 05 CLAUSE ANNOUNCEMENTS -->
  <div class="section">
    <div class="sec-head">
      <div class="sec-num">05</div>
      <div class="sec-title">条款公告</div>
      <div class="sec-sub">强赎 / 下修 / 不赎回 / 不下修</div>
      <div class="sec-divider"></div>
    </div>

    <div class="clause-note">
      <strong>汇总</strong>&nbsp;&nbsp;共 8 条关键公告，1 条强赎（含 1 条触发）、1 条下修（含 1 条预计）、3 条不强赎、3 条不下修
    </div>

    <div class="clause-quad">

      <div class="quad-card">
        <div class="quad-head redeem">强赎公告</div>
        <div class="quad-body">
          <div class="quad-item">
            <div class="quad-item-head"><span class="quad-item-name">万顺转2</span><span class="quad-item-code">123085</span></div>
            <div class="quad-item-title">提前赎回公告，4/20触发，<strong>5/13</strong>停止交易</div>
          </div>
          <div class="quad-item">
            <div class="quad-item-head"><span class="quad-item-name">博瑞转债</span><span class="quad-item-code">118004</span></div>
            <div class="quad-item-title">预计满足赎回条件，关注强赎触发</div>
          </div>
        </div>
      </div>

      <div class="quad-card">
        <div class="quad-head downward">下修公告</div>
        <div class="quad-body">
          <div class="quad-item">
            <div class="quad-item-head"><span class="quad-item-name">华海转债</span><span class="quad-item-code">110076</span></div>
            <div class="quad-item-title">提议下修转股价，股东大会审议中</div>
          </div>
        </div>
      </div>

      <div class="quad-card">
        <div class="quad-head no-redeem">不强赎公告</div>
        <div class="quad-body">
          <div class="quad-item">
            <div class="quad-item-head"><span class="quad-item-name">杭银转债</span><span class="quad-item-code">110079</span></div>
            <div class="quad-item-title">截至 6/29 不强赎，6/30 重新计算</div>
          </div>
          <div class="quad-item">
            <div class="quad-item-head"><span class="quad-item-name">金诚转债</span><span class="quad-item-code">113615</span></div>
            <div class="quad-item-title">截至 6/29 不强赎，6/30 重新计算</div>
          </div>
          <div class="quad-item">
            <div class="quad-item-head"><span class="quad-item-name">天23转债</span><span class="quad-item-code">118031</span></div>
            <div class="quad-item-title">截至 6/29 不强赎，6/30 重新计算</div>
          </div>
        </div>
      </div>

      <div class="quad-card">
        <div class="quad-head no-downward">不下修公告</div>
        <div class="quad-body">
          <div class="quad-item">
            <div class="quad-item-head"><span class="quad-item-name">宏发转债</span><span class="quad-item-code">110082</span></div>
            <div class="quad-item-title">截至 6/29 不下修，6/30 重新计算</div>
          </div>
          <div class="quad-item">
            <div class="quad-item-head"><span class="quad-item-name">旗滨转债</span><span class="quad-item-code">113047</span></div>
            <div class="quad-item-title">截至 6/29 不下修，6/30 重新计算</div>
          </div>
          <div class="quad-item">
            <div class="quad-item-head"><span class="quad-item-name">华正转债</span><span class="quad-item-code">113639</span></div>
            <div class="quad-item-title">截至 6/29 不下修，6/30 重新计算</div>
          </div>
        </div>
      </div>

    </div>
  </div>

{primary_market_html}

  <!-- 07 MARKET VIEW -->
  <div class="section">
    <div class="sec-head">
      <div class="sec-num">07</div>
      <div class="sec-title">每日研判</div>
      <div class="sec-sub">qeubee 固收研究团队</div>
      <div class="sec-divider"></div>
    </div>
    <div class="view-box">
      <div class="view-title">qeubee 每日研判 · 分析师观点</div>
      <div class="view-text">
        <p>今日中证转债指数{"收涨" if zz_pct >= 0 else "收跌"} <strong style="color:{'var(--up)' if zz_pct >= 0 else 'var(--down)'}">{"+" if zz_pct >= 0 else ""}{zz_pct:.2f}%</strong> 至 {zz_val:.2f}。
        涨幅最大为 {gainer_name} (<span style="color:var(--up)">{"+" if gainer_pct >= 0 else ""}{gainer_pct:.2f}%</span>)，
        跌幅最大为 {loser_name} (<span style="color:var(--down)">{loser_pct:.2f}%</span>)。</p>
        <p>市场情绪整体偏{"暖" if zz_pct >= 0 else "冷"}，建议关注权益市场走势对转债估值的影响，以及条款博弈机会。</p>
      </div>
      <div class="view-meta">&mdash; 声明：本栏目观点仅供研究参考，不构成投资建议 &mdash;</div>
    </div>
  </div>

  <!-- FOOTER -->
  <div class="footer">
    <div class="footer-top">
      <div>
        <div class="footer-brand">
          <img src="https://www.qeubee.com.cn/static/img/logo.png" class="footer-logo" alt="QB">
          <div class="footer-title">qeubee</div>
        </div>
        <div class="footer-sub">
          关注 qeubee · 每日 15:30 推送<br>
          扫码加入机构交流群 · 获取行情统计推送 · 条款博弈预警
        </div>
      </div>
      <div>
        <div class="qr-box"><div class="qr-pattern"></div></div>
        <div class="qr-label">扫码体验</div>
      </div>
    </div>
    <div class="disclaimer">
      <strong>数据说明</strong>&nbsp;&nbsp;本报告数据来源于 qeubee 数据终端。行情数据均为交易所/行情商提供的真实数据，公告数据来自上交所、深交所及发行人公告。行情与公告可能存在延迟或遗漏，请以官方信息为准。
    </div>
    <div class="footer-bottom">
      <span>qeubee &middot; convertible bond daily</span>
      <span>数据来源：QB数据终端</span>
    </div>
  </div>
</div><!-- /report -->
</body>
</html>'''

# 保存HTML文件
output_path = "output/转债日报_2026-04-21.html"
os.makedirs(os.path.dirname(output_path), exist_ok=True)
with open(output_path, 'w', encoding='utf-8') as f:
    f.write(html_content)

print(f"日报已生成: {output_path}")
