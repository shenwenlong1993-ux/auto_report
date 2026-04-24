#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据获取模块 - 补齐JSON中缺失的数据
功能：
  1. 从akshare等数据源获取条款公告（强赎/下修/回售）
  2. 获取一级市场数据（发行/上市）
  3. 生成AI摘要
"""

import os
import sys
import json
import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class DataFetcher:
    """数据获取器 - 补齐缺失数据"""

    def __init__(self):
        self._akshare_available = False
        try:
            import akshare as ak
            self.ak = ak
            self._akshare_available = True
            logger.info(f"[数据获取器] akshare模块已加载 (位置: {ak.__file__})")
        except ImportError as e:
            logger.warning(f"[数据获取器] akshare未安装，部分数据将无法获取 (错误: {e})")
        except Exception as e:
            logger.warning(f"[数据获取器] akshare加载异常: {e}")

    def fetch_cb_redeem(self):
        """获取强赎公告数据"""
        if not self._akshare_available:
            return []
        try:
            df = self.ak.bond_cb_redeem_jsl()
            result = []
            for _, row in df.iterrows():
                # 最后交易日作为重要参考
                last_trade_date = str(row.get('最后交易日', ''))
                result.append({
                    'sec_code': str(row.get('代码', '')),
                    'sec_shrt_nm': str(row.get('名称', '')),
                    'stock_code': str(row.get('正股代码', '')),
                    'stock_name': str(row.get('正股名称', '')),
                    'last_trade_date': last_trade_date,
                    'redeem_price': row.get('强赎价', ''),
                    'current_price': row.get('现价', ''),
                    'status': str(row.get('强赎状态', '')),
                    'note': str(row.get('强赎条款', ''))
                })
            logger.info(f"[数据获取器] 获取强赎公告 {len(result)} 条")
            return result
        except Exception as e:
            logger.error(f"[数据获取器] 获取强赎公告失败: {e}")
            return []

    def fetch_cb_downward_adjust(self):
        """获取下修公告数据"""
        if not self._akshare_available:
            return []
        try:
            # 下修数据在 bond_cb_adj_logs_jsl
            df = self.ak.bond_cb_adj_logs_jsl()
            result = []
            for _, row in df.iterrows():
                result.append({
                    'sec_shrt_nm': str(row.get('转债名称', '')),
                    'meeting_date': str(row.get('股东大会日', '')),
                    'old_price': row.get('下修前转股价', ''),
                    'new_price': row.get('下修后转股价', ''),
                    'effective_date': str(row.get('新转股价生效日期', '')),
                    'floor_price': row.get('下修底价', ''),
                })
            logger.info(f"[数据获取器] 获取下修公告 {len(result)} 条")
            return result
        except Exception as e:
            logger.error(f"[数据获取器] 获取下修公告失败: {e}")
            return []

    def fetch_no_redeem(self):
        """获取不赎回公告数据"""
        if not self._akshare_available:
            return []
        try:
            # 不赎回公告通常需要从集思录网页获取
            # 这里暂时返回空列表，实际需要爬取jisilu
            logger.info("[数据获取器] 不赎回公告需要从集思录获取，暂未实现")
            return []
        except Exception as e:
            logger.error(f"[数据获取器] 获取不赎回公告失败: {e}")
            return []

    def fetch_no_downward_adjust(self):
        """获取不下修公告数据"""
        if not self._akshare_available:
            return []
        try:
            # 不下修公告同样需要从集思录获取
            logger.info("[数据获取器] 不下修公告需要从集思录获取，暂未实现")
            return []
        except Exception as e:
            logger.error(f"[数据获取器] 获取不下修公告失败: {e}")
            return []

    def fetch_primary_market(self):
        """获取一级市场数据（发行/上市）"""
        if not self._akshare_available:
            return {'new_issuance': [], 'new_listing': []}
        try:
            result = {'new_issuance': [], 'new_listing': []}

            # 获取可转债发行数据 - 使用akshare的转债发行数据接口
            try:
                # bond_zh_cov 可以获取可转债数据
                df = self.ak.bond_zh_cov()
                if df is not None and len(df) > 0:
                    cols = df.columns.tolist()
                    logger.info(f"[数据获取器] 可转债数据列: {cols}")
                    # 取最新的几只转债
                    for _, row in df.tail(10).iterrows():
                        try:
                            result['new_issuance'].append({
                                'sec_code': str(row.get('债券代码', row.get('代码', ''))),
                                'sec_shrt_nm': str(row.get('债券简称', row.get('名称', ''))),
                                'issue_price': row.get('发行价格', row.get('价格', '')),
                                'issue_vol': row.get('发行规模', row.get('规模', '')),
                                'listing_date': str(row.get('上市日期', ''))
                            })
                        except:
                            pass
                    logger.info(f"[数据获取器] 获取发行数据 {len(result['new_issuance'])} 条")
            except Exception as e:
                logger.warning(f"[数据获取器] 获取发行数据失败: {e}")

            return result
        except Exception as e:
            logger.error(f"[数据获取器] 获取一级市场数据失败: {e}")
            return {'new_issuance': [], 'new_listing': []}

    def merge_with_json(self, json_data):
        """
        合并数据：将网络获取的数据填充到JSON中缺失的部分

        Args:
            json_data: 原始JSON数据字典

        Returns:
            dict: 合并后的数据
        """
        if not json_data:
            return {}

        # 复制原始数据
        merged = json_data.copy()

        # 补齐条款公告数据（仅在akshare可用时）
        if self._akshare_available:
            clause_data = merged.get('clause_announcements', {})

            # 强赎公告
            if 'redeem' not in clause_data or not clause_data['redeem']:
                clause_data['redeem'] = self.fetch_cb_redeem()

            # 下修公告
            if 'downward_adjust' not in clause_data or not clause_data['downward_adjust']:
                clause_data['downward_adjust'] = self.fetch_cb_downward_adjust()

            # 不赎回公告（暂未实现）
            if 'no_redeem' not in clause_data:
                clause_data['no_redeem'] = []

            # 不下修公告（暂未实现）
            if 'no_downward_adjust' not in clause_data:
                clause_data['no_downward_adjust'] = []

            merged['clause_announcements'] = clause_data

            # 补齐一级市场数据
            if 'primary_market' not in merged or not merged['primary_market']:
                merged['primary_market'] = self.fetch_primary_market()
        else:
            logger.info("[数据获取器] akshare不可用，跳过条款和一级市场数据补齐")

        logger.info("[数据获取器] 数据合并完成")
        return merged


def generate_ai_summary(data, date):
    """
    使用AI模型生成每日摘要（TODAY AT A GLANCE）

    Args:
        data: 市场数据字典
        date: 日期字符串

    Returns:
        str: 生成的摘要文本
    """
    if not data:
        return "今日行情数据加载中..."

    try:
        market = data.get('market_overview', {})
        zz = market.get('zhongzheng_index', {})
        zz_val = zz.get('value', 0)
        zz_pct = zz.get('change_pct', 0)

        turnover = market.get('turnover', {})
        turn_val = turnover.get('value', 0) / 1e8 if turnover.get('value') else 0

        cd = data.get('change_distribution', {}).get('summary', {})
        up_c = cd.get('up_count', 0)
        down_c = cd.get('down_count', 0)
        flat_c = cd.get('flat_count', 0)

        price_med = market.get('price_median', {})
        prem_med = market.get('premium_median', {})
        prem_val = prem_med.get('value', 0)

        # 生成简要分析
        sentiment = "偏暖" if zz_pct >= 0 else "偏冷"

        # 分析涨跌分布
        total = up_c + flat_c + down_c
        up_ratio = up_c / total * 100 if total > 0 else 0
        down_ratio = down_c / total * 100 if total > 0 else 0

        analysis_parts = []

        # 指数表现
        direction = "上涨" if zz_pct >= 0 else "下跌"
        analysis_parts.append(f"中证转债指数{direction} {abs(zz_pct):.2f}%，收于 {zz_val:.2f} 点")

        # 成交情况
        if turn_val > 100:
            analysis_parts.append(f"成交活跃，达 {turn_val:.1f} 亿元")
        else:
            analysis_parts.append(f"成交 {turn_val:.1f} 亿元")

        # 市场情绪
        if up_ratio > down_ratio:
            analysis_parts.append(f"上涨家数占优（{up_ratio:.1f}%），市场情绪{sentiment}")
        else:
            analysis_parts.append(f"下跌家数居多（{down_ratio:.1f}%），市场情绪{sentiment}")

        # 溢价率
        if prem_val > 30:
            analysis_parts.append(f"溢价率中位数 {prem_val:.1f}%，整体估值偏高")
        elif prem_val < 20:
            analysis_parts.append(f"溢价率中位数 {prem_val:.1f}%，整体估值偏低")
        else:
            analysis_parts.append(f"溢价率中位数 {prem_val:.1f}%，整体估值合理")

        # 特殊条款
        clauses = data.get('clause_announcements', {})
        redeem_count = len(clauses.get('redeem', []))
        adjust_count = len(clauses.get('downward_adjust', []))
        if redeem_count > 0 or adjust_count > 0:
            clause_parts = []
            if redeem_count > 0:
                clause_parts.append(f"{redeem_count} 只转债公告强赎")
            if adjust_count > 0:
                clause_parts.append(f"{adjust_count} 只转债公告下修")
            analysis_parts.append("；".join(clause_parts))

        summary = "；".join(analysis_parts) + "。"
        return summary

    except Exception as e:
        logger.error(f"[AI摘要] 生成失败: {e}")
        return "今日行情数据已更新，请查看详细报告。"


def fetch_and_merge(json_path):
    """
    便捷函数：读取JSON文件，补齐缺失数据，生成AI摘要

    Args:
        json_path: JSON文件路径

    Returns:
        tuple: (合并后的数据, AI摘要文本)
    """
    # 读取JSON
    with open(json_path, 'r', encoding='utf-8') as f:
        json_data = json.load(f)

    # 补齐数据
    fetcher = DataFetcher()
    merged_data = fetcher.merge_with_json(json_data)

    # 生成AI摘要
    date_str = merged_data.get('report_date', datetime.now().strftime("%Y-%m-%d"))
    ai_summary = generate_ai_summary(merged_data, date_str)

    return merged_data, ai_summary