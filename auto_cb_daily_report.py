#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
qeubee 转债日报自动化脚本
=====================================
功能：
  1. 从指定邮箱下载当日JSON行情数据
  2. 解析JSON数据生成高保真HTML日报
  3. 将日报发送至指定邮箱

使用方法：
  1. 填写 config.py 中的邮箱配置和参数
  2. 直接运行: python auto_cb_daily_report.py
  3. 或使用定时任务调度（crontab/Windows任务计划）

定时任务示例（Linux crontab）：
  # 每日15:10下载JSON，15:35生成并发送日报
  10 15 * * 1-5 cd /path/to/auto_report && python auto_cb_daily_report.py --download-only
  35 15 * * 1-5 cd /path/to/auto_report && python auto_cb_daily_report.py --generate-only

  # 一键模式（下载+生成+发送）
  35 15 * * 1-5 cd /path/to/auto_report && python auto_cb_daily_report.py

作者：AI Assistant
版本：v1.0
"""

import os
import sys
import time
import logging
import argparse
import shutil
from datetime import datetime, timedelta

# 打印Python环境信息（用于调试）
print(f"[环境] Python路径: {sys.executable}")
print(f"[环境] Python版本: {sys.version}")
print(f"[环境] sys.path: {sys.path[:3]}...")

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 清理Python缓存（避免因缓存导致的模块加载问题）
for root, dirs, files in os.walk('.'):
    for d in dirs:
        if d == '__pycache__':
            try:
                shutil.rmtree(os.path.join(root, d))
                print(f"[缓存清理] 已清理: {os.path.join(root, d)}")
            except Exception as e:
                pass
    for f in files:
        if f.endswith('.pyc'):
            try:
                os.remove(os.path.join(root, f))
            except:
                pass

import config
from email_handler import EmailDownloader, EmailSender
from report_generator import ReportGenerator
from html2image import html_to_image


# ============================================================
#  日志配置
# ============================================================

def setup_logging():
    """配置日志输出"""
    log_dir = os.path.dirname(config.LOG_FILE) if config.LOG_FILE else './logs'
    os.makedirs(log_dir, exist_ok=True)
    
    log_format = '%(asctime)s [%(levelname)s] %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # 文件日志
    file_handler = logging.FileHandler(config.LOG_FILE, encoding='utf-8')
    file_handler.setFormatter(logging.Formatter(log_format, date_format))
    
    # 控制台日志
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(logging.Formatter(log_format, date_format))
    
    # 根日志配置
    logger = logging.getLogger()
    logger.setLevel(getattr(logging, config.LOG_LEVEL.upper(), logging.INFO))
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


logger = setup_logging()


# ============================================================
#  核心流程
# ============================================================

class DailyReportWorkflow:
    """转债日报自动化工作流"""

    def __init__(self):
        self.json_path = ""
        self.html_path = ""
        self.image_path = ""
        self.report_date = config.REPORT_DATE or datetime.now().strftime("%Y-%m-%d")

    def step1_download_json(self):
        """
        第一步：从邮箱下载JSON行情数据
        
        Returns:
            str: JSON文件路径，失败返回空字符串
        """
        logger.info("=" * 60)
        logger.info("[Step 1] 从邮箱下载JSON行情数据")
        logger.info("=" * 60)
        
        # 验证配置
        if not all([config.IMAP_SERVER, config.IMAP_USER, config.IMAP_PASSWORD]):
            logger.error("[Step 1] IMAP配置不完整，请检查config.py")
            return ""
        
        downloader = EmailDownloader(
            config.IMAP_SERVER,
            config.IMAP_PORT,
            config.IMAP_USER,
            config.IMAP_PASSWORD
        )
        
        json_path = ""
        retry = 0
        
        while retry < config.MAX_RETRY and not json_path:
            retry += 1
            logger.info(f"[Step 1] 第 {retry}/{config.MAX_RETRY} 次尝试...")
            
            try:
                if not downloader.connect():
                    time.sleep(config.RETRY_INTERVAL)
                    continue
                
                # 搜索邮件
                msg_ids = downloader.find_json_mail(
                    config.JSON_MAIL_SUBJECT_KEYWORD,
                    config.JSON_MAIL_SENDER,
                    config.MAIL_SEARCH_HOURS
                )
                
                if not msg_ids:
                    logger.warning(f"[Step 1] 未找到包含'{config.JSON_MAIL_SUBJECT_KEYWORD}'的邮件")
                    time.sleep(config.RETRY_INTERVAL)
                    continue
                
                # 下载最新的附件
                latest_id = msg_ids[-1]
                json_path = downloader.download_attachment(
                    latest_id,
                    config.JSON_DOWNLOAD_DIR,
                    config.JSON_ATTACHMENT_NAME_PATTERN
                )
                
                if json_path and config.DELETE_PROCESSED_MAIL:
                    downloader.delete_mail(latest_id)
            
            except Exception as e:
                logger.error(f"[Step 1] 下载过程出错: {e}")
            
            finally:
                downloader.disconnect()
            
            if not json_path:
                time.sleep(config.RETRY_INTERVAL)
        
        if json_path:
            self.json_path = json_path
            logger.info(f"[Step 1] JSON文件下载成功: {json_path}")
        else:
            logger.error("[Step 1] JSON文件下载失败，已达到最大重试次数")
        
        return json_path

    def step2_generate_report(self, json_path=None):
        """
        第二步：生成日报HTML
        
        Args:
            json_path: JSON文件路径，None则使用self.json_path
        
        Returns:
            str: HTML文件路径，失败返回空字符串
        """
        logger.info("=" * 60)
        logger.info("[Step 2] 生成日报HTML")
        logger.info("=" * 60)
        
        json_path = json_path or self.json_path
        
        if not json_path or not os.path.exists(json_path):
            logger.error(f"[Step 2] JSON文件不存在: {json_path}")
            
            # 尝试查找downloads目录中的最新JSON
            if os.path.exists(config.JSON_DOWNLOAD_DIR):
                json_files = sorted(
                    [f for f in os.listdir(config.JSON_DOWNLOAD_DIR) if f.endswith('.json')],
                    key=lambda x: os.path.getmtime(os.path.join(config.JSON_DOWNLOAD_DIR, x)),
                    reverse=True
                )
                if json_files:
                    json_path = os.path.join(config.JSON_DOWNLOAD_DIR, json_files[0])
                    logger.info(f"[Step 2] 使用最新的JSON文件: {json_path}")
                else:
                    logger.error("[Step 2] downloads目录中没有JSON文件")
                    return ""
            else:
                return ""
        
        try:
            # 创建生成器
            generator = ReportGenerator(json_path)
            generator.set_date(self.report_date)
            
            # 生成文件名
            filename = config.HTML_FILENAME_FORMAT.format(date=self.report_date.replace("-", ""))
            output_path = os.path.join(config.HTML_OUTPUT_DIR, filename)
            
            # 生成HTML
            html_path = generator.generate_html(output_path)
            
            if html_path:
                self.html_path = html_path
                logger.info(f"[Step 2] 日报HTML生成成功: {html_path}")
                return html_path
            else:
                logger.error("[Step 2] HTML生成失败")
                return ""
        
        except Exception as e:
            logger.error(f"[Step 2] 生成过程出错: {e}", exc_info=True)
            return ""

    def step3_generate_image(self, html_path=None):
        """
        第三步（可选）：生成高清图片

        Args:
            html_path: HTML文件路径，None则使用self.html_path

        Returns:
            str: 图片路径，失败返回空字符串
        """
        logger.info("=" * 60)
        logger.info("[Step 3] 生成高清日报图片")
        logger.info("=" * 60)

        html_path = html_path or self.html_path

        if not html_path or not os.path.exists(html_path):
            logger.error(f"[Step 3] HTML文件不存在: {html_path}")
            return ""

        try:
            # 生成图片路径
            html_dir = os.path.dirname(html_path)
            html_name = os.path.splitext(os.path.basename(html_path))[0]
            image_path = os.path.join(html_dir, f"{html_name}_hd.png")

            # 使用html2image生成图片
            self.image_path = html_to_image(html_path, image_path, for_wechat=True)

            if self.image_path:
                logger.info(f"[Step 3] 日报图片生成成功: {self.image_path}")
                return self.image_path
            else:
                logger.error("[Step 3] 日报图片生成失败")
                return ""

        except Exception as e:
            logger.error(f"[Step 3] 图片生成过程出错: {e}", exc_info=True)
            return ""

    def step4_send_email(self, html_path=None, image_path=None):
        """
        第三步：发送日报邮件
        
        Args:
            html_path: HTML文件路径，None则使用self.html_path
        
        Returns:
            bool: 发送是否成功
        """
        logger.info("=" * 60)
        logger.info("[Step 3] 发送日报邮件")
        logger.info("=" * 60)
        
        html_path = html_path or self.html_path
        
        if not html_path or not os.path.exists(html_path):
            logger.error(f"[Step 3] HTML文件不存在: {html_path}")
            return False
        
        # 验证SMTP配置
        if not all([config.SMTP_SERVER, config.SMTP_USER, config.SMTP_PASSWORD]):
            logger.error("[Step 3] SMTP配置不完整，请检查config.py")
            return False
        
        if not config.DAILY_REPORT_RECIPIENTS:
            logger.error("[Step 3] 收件人列表为空，请检查config.py")
            return False
        
        # 读取HTML内容
        with open(html_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        # 发送邮件
        sender = EmailSender(
            config.SMTP_SERVER,
            config.SMTP_PORT,
            config.SMTP_USER,
            config.SMTP_PASSWORD,
            config.SMTP_SENDER_NAME,
            self.report_date
        )

        # 生成邮件主题
        subject = f"qeubee转债日报 | {self.report_date} | 收盘复盘"

        success = False
        retry = 0

        while retry < config.MAX_RETRY and not success:
            retry += 1
            logger.info(f"[Step 4] 第 {retry}/{config.MAX_RETRY} 次尝试发送...")

            success = sender.send_report(
                config.DAILY_REPORT_RECIPIENTS,
                subject,
                html_content,
                html_path,
                config.SEND_HTML_INLINE,
                image_path
            )

            if not success:
                time.sleep(config.RETRY_INTERVAL)

        if success:
            logger.info(f"[Step 4] 日报邮件发送成功!")
        else:
            logger.error(f"[Step 4] 日报邮件发送失败，已达到最大重试次数")

        return success

    def run_full(self):
        """执行完整流程：下载 -> 生成 -> 发送"""
        logger.info("\n" + "=" * 60)
        logger.info("qeubee 转债日报自动化流程开始")
        logger.info(f"日期: {self.report_date}")
        logger.info("=" * 60 + "\n")
        
        # Step 1: 下载JSON
        json_path = self.step1_download_json()
        if not json_path:
            logger.error("流程中断：JSON下载失败")
            return False
        
        # Step 2: 生成HTML
        html_path = self.step2_generate_report(json_path)
        if not html_path:
            logger.error("流程中断：HTML生成失败")
            return False

        # Step 3: 生成高清图片
        image_path = self.step3_generate_image(html_path)
        # 图片生成失败不中断流程，继续发送邮件（图片可选）

        # Step 4: 发送邮件
        success = self.step4_send_email(html_path, image_path if image_path else None)

        # 汇总
        logger.info("\n" + "=" * 60)
        if success:
            logger.info("流程完成: 成功")
        else:
            logger.info("流程完成: 邮件发送失败，但HTML已生成")
        logger.info(f"JSON文件: {json_path}")
        logger.info(f"HTML文件: {html_path}")
        if image_path:
            logger.info(f"图片文件: {image_path}")
        logger.info("=" * 60 + "\n")

        return success


# ============================================================
#  命令行入口
# ============================================================

def main():
    parser = argparse.ArgumentParser(
        description='qeubee 转债日报自动化脚本',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
使用示例:
  # 完整流程（下载+生成+发送）
  python auto_cb_daily_report.py

  # 仅下载JSON
  python auto_cb_daily_report.py --download-only

  # 仅生成日报（使用已有的JSON）
  python auto_cb_daily_report.py --generate-only

  # 仅发送邮件（使用已有的HTML）
  python auto_cb_daily_report.py --send-only

  # 指定日期
  python auto_cb_daily_report.py --date 2026-04-21

  # 指定JSON文件路径
  python auto_cb_daily_report.py --json /path/to/data.json
        '''
    )
    
    parser.add_argument('--date', type=str, default='',
                        help='指定日报日期 (格式: YYYY-MM-DD)')
    parser.add_argument('--json', type=str, default='',
                        help='指定JSON文件路径（跳过下载步骤）')
    parser.add_argument('--html', type=str, default='',
                        help='指定HTML文件路径（跳过生成步骤）')
    parser.add_argument('--download-only', action='store_true',
                        help='仅执行下载JSON步骤')
    parser.add_argument('--generate-only', action='store_true',
                        help='仅执行生成HTML步骤')
    parser.add_argument('--send-only', action='store_true',
                        help='仅执行发送邮件步骤')
    
    args = parser.parse_args()
    
    # 创建工作流
    workflow = DailyReportWorkflow()
    
    # 设置日期
    if args.date:
        workflow.report_date = args.date
    
    # 设置JSON路径
    if args.json:
        workflow.json_path = args.json
    
    # 设置HTML路径
    if args.html:
        workflow.html_path = args.html
    
    # 根据参数执行对应步骤
    if args.download_only:
        # 仅下载
        result = workflow.step1_download_json()
        sys.exit(0 if result else 1)
    
    elif args.generate_only:
        # 仅生成HTML
        result = workflow.step2_generate_report()
        sys.exit(0 if result else 1)

    elif args.send_only:
        # 仅发送邮件
        result = workflow.step4_send_email()
        sys.exit(0 if result else 1)

    else:
        # 完整流程
        # 如果指定了JSON路径，跳过下载
        if args.json:
            workflow.step2_generate_report(args.json)
            image_path = workflow.step3_generate_image()
            workflow.step4_send_email(image_path=image_path if image_path else None)
        # 如果指定了HTML路径，跳过下载和生成
        elif args.html:
            image_path = workflow.step3_generate_image(args.html)
            workflow.step4_send_email(args.html, image_path if image_path else None)
        else:
            workflow.run_full()


if __name__ == '__main__':
    main()
