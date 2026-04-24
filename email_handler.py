#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
邮件处理模块
功能：
  1. IMAP连接邮箱，搜索并下载JSON行情数据附件
  2. SMTP发送日报邮件（支持HTML内嵌 + 附件）
"""

import os
import re
import sys
import time
import json
import logging
import imaplib
import email
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from email.utils import formataddr
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class EmailDownloader:
    """IMAP邮件下载器 - 用于从邮箱下载JSON行情数据"""

    def __init__(self, server, port, user, password):
        self.server = server
        self.port = port
        self.user = user
        self.password = password
        self.mail = None

    def connect(self):
        """连接IMAP服务器"""
        try:
            self.mail = imaplib.IMAP4_SSL(self.server, self.port)
            self.mail.login(self.user, self.password)
            logger.info(f"[IMAP] 成功登录邮箱: {self.user}")
            return True
        except Exception as e:
            logger.error(f"[IMAP] 登录失败: {e}")
            return False

    def disconnect(self):
        """断开IMAP连接"""
        if self.mail:
            try:
                self.mail.close()
                self.mail.logout()
                logger.info("[IMAP] 已断开连接")
            except Exception as e:
                logger.warning(f"[IMAP] 断开连接时出错: {e}")

    def find_json_mail(self, subject_keyword, sender="", hours=24):
        """
        搜索包含JSON附件的邮件
        
        Args:
            subject_keyword: 邮件主题关键词
            sender: 发件人邮箱（可选过滤）
            hours: 搜索最近N小时的邮件
        
        Returns:
            list: 符合条件的邮件ID列表
        """
        try:
            self.mail.select("INBOX")
            
            # 构建搜索条件
            since_date = (datetime.now() - timedelta(hours=hours)).strftime("%d-%b-%Y")
            
            # 使用IMAP标准格式，避免中文字符直接出现在search criteria中
            # 先搜索发件人和日期范围，然后在结果中过滤主题
            search_criteria_list = []
            if sender:
                search_criteria_list.append(f'(FROM "{sender}")')
            search_criteria_list.append(f'(SINCE "{since_date}")')
            
            # 分步搜索：先按发件人和日期搜索
            base_criteria = ' '.join(search_criteria_list)
            logger.info(f"[IMAP] 基础搜索条件: {base_criteria}")
            status, messages = self.mail.search(None, base_criteria)
            
            if status != 'OK':
                logger.warning("[IMAP] 未找到符合条件的邮件")
                return []
            
            all_msg_ids = messages[0].split()
            if not all_msg_ids:
                logger.warning("[IMAP] 未找到符合条件的邮件")
                return []

            # 调试：打印所有找到的邮件主题和发件人
            logger.info(f"[IMAP] 搜索到 {len(all_msg_ids)} 封邮件，开始逐个检查...")
            for msg_id in all_msg_ids[:10]:  # 只打印前10封
                try:
                    status, msg_data = self.mail.fetch(msg_id, '(BODY.PEEK[HEADER.FIELDS (SUBJECT FROM)])')
                    if status == 'OK' and msg_data[0]:
                        header_data = msg_data[0][1].decode('utf-8', errors='replace')
                        logger.info(f"[IMAP] 邮件 {msg_id}: {header_data[:200]}")
                except Exception as e:
                    logger.warning(f"[IMAP] 获取邮件头失败: {e}")

            # 在结果中按主题关键词过滤（避免中文字符编码问题）
            filtered_msg_ids = []
            for msg_id in all_msg_ids:
                try:
                    status, msg_data = self.mail.fetch(msg_id, '(BODY.PEEK[HEADER.FIELDS (SUBJECT)])')
                    if status == 'OK' and msg_data[0]:
                        raw_subject = msg_data[0][1].decode('utf-8', errors='replace')
                        # 解码MIME编码的主题
                        decoded_parts = email.header.decode_header(raw_subject)
                        subject_header = ''
                        for part, charset in decoded_parts:
                            if isinstance(part, bytes):
                                subject_header += part.decode(charset or 'utf-8', errors='replace')
                            else:
                                subject_header += part
                        if subject_keyword in subject_header:
                            filtered_msg_ids.append(msg_id)
                except Exception as e:
                    logger.warning(f"[IMAP] 获取邮件主题失败: {e}")
                    continue
            
            logger.info(f"[IMAP] 找到 {len(filtered_msg_ids)} 封符合条件的邮件")
            return filtered_msg_ids
        
        except Exception as e:
            logger.error(f"[IMAP] 搜索邮件失败: {e}")
            return []

    def download_attachment(self, msg_id, download_dir, filename_pattern="cb_daily_report"):
        """
        下载邮件中的JSON附件
        
        Args:
            msg_id: 邮件ID
            download_dir: 下载保存目录
            filename_pattern: 附件文件名匹配模式
        
        Returns:
            str: 下载的JSON文件路径，失败返回空字符串
        """
        try:
            status, msg_data = self.mail.fetch(msg_id, '(RFC822)')
            if status != 'OK':
                return ""
            
            raw_email = msg_data[0][1]
            email_message = email.message_from_bytes(raw_email)
            
            # 获取邮件主题和发件人
            subject = self._decode_header(email_message['Subject'])
            from_addr = email_message['From']
            logger.info(f"[IMAP] 处理邮件: {subject} | 来自: {from_addr}")
            
            # 遍历附件
            for part in email_message.walk():
                if part.get_content_maintype() == 'multipart':
                    continue
                if part.get('Content-Disposition') is None:
                    continue
                
                filename = part.get_filename()
                if not filename:
                    continue
                
                # 检查是否为JSON文件且文件名匹配
                if filename_pattern.lower() in filename.lower() and filename.lower().endswith('.json'):
                    # 确保下载目录存在
                    os.makedirs(download_dir, exist_ok=True)
                    
                    # 保存附件
                    filepath = os.path.join(download_dir, filename)
                    with open(filepath, 'wb') as f:
                        f.write(part.get_payload(decode=True))
                    
                    logger.info(f"[IMAP] 附件已下载: {filepath} ({os.path.getsize(filepath)} bytes)")
                    return filepath
            
            logger.warning(f"[IMAP] 邮件中未找到匹配的JSON附件 (pattern: {filename_pattern})")
            return ""
        
        except Exception as e:
            logger.error(f"[IMAP] 下载附件失败: {e}")
            return ""

    def delete_mail(self, msg_id):
        """删除已处理的邮件"""
        try:
            self.mail.store(msg_id, '+FLAGS', '\\Deleted')
            self.mail.expunge()
            logger.info(f"[IMAP] 邮件 {msg_id.decode()} 已删除")
        except Exception as e:
            logger.warning(f"[IMAP] 删除邮件失败: {e}")

    @staticmethod
    def _decode_header(header_str):
        """解码邮件头中的中文"""
        if not header_str:
            return ""
        decoded = email.header.decode_header(header_str)
        result = []
        for part, charset in decoded:
            if isinstance(part, bytes):
                result.append(part.decode(charset or 'utf-8', errors='replace'))
            else:
                result.append(part)
        return ''.join(result)


class EmailSender:
    """SMTP邮件发送器 - 用于发送日报邮件"""

    def __init__(self, server, port, user, password, sender_name="qeubee转债日报", report_date=None):
        self.server = server
        self.port = port
        self.user = user
        self.password = password
        self.sender_name = sender_name
        self.report_date = report_date

    def send_report(self, recipients, subject, html_content, attachment_path=None, send_inline=True, image_path=None):
        """
        发送日报邮件

        Args:
            recipients: 收件人邮箱列表
            subject: 邮件主题
            html_content: 日报HTML内容
            attachment_path: 附加的HTML文件路径（仅用于send_inline=False时作为附件）
            send_inline: 是否在邮件正文中显示日报

        Returns:
            bool: 发送是否成功
        """
        try:
            # 创建邮件 - 使用'related'以支持内嵌资源（如SVG sparkline）
            msg = MIMEMultipart('related')
            msg['From'] = formataddr((self.sender_name, self.user))
            msg['To'] = ', '.join(recipients)
            msg['Subject'] = subject
            msg['Date'] = email.utils.formatdate(localtime=True)

            if send_inline:
                # 将HTML作为邮件正文发送
                # 使用text/html类型，charset指定utf-8确保中文正确显示
                html_part = MIMEText(html_content, 'html', 'utf-8')
                msg.attach(html_part)
                logger.info("[SMTP] HTML内容已作为邮件正文发送")

                # 附加高清图片
                if image_path and os.path.exists(image_path):
                    with open(image_path, 'rb') as f:
                        image_data = f.read()
                    image_part = MIMEBase('application', 'octet-stream')
                    image_part.set_payload(image_data)
                    encoders.encode_base64(image_part)
                    image_filename = f"转债日报_{self.report_date}.png" if hasattr(self, 'report_date') else os.path.basename(image_path)
                    image_filename_utf8 = ('attachment; filename*="utf-8\'\'%s"' % image_filename.encode('utf-8'))
                    image_part.add_header('Content-Disposition', image_filename_utf8)
                    msg.attach(image_part)
                    logger.info(f"[SMTP] 日报图片已附加: {image_filename}")

                # 同时附加HTML文件作为备份
                if attachment_path and os.path.exists(attachment_path):
                    with open(attachment_path, 'rb') as f:
                        attachment = MIMEBase('application', 'octet-stream')
                        attachment.set_payload(f.read())
                    encoders.encode_base64(attachment)
                    # 使用中文文件名
                    from email.utils import formatdate
                    filename_utf8 = ('attachment; filename*="utf-8\'\'%s"'
                                     % os.path.basename(attachment_path).encode('utf-8'))
                    attachment.add_header('Content-Disposition', filename_utf8)
                    msg.attach(attachment)
                    logger.info(f"[SMTP] HTML附件已添加: {os.path.basename(attachment_path)}")
            else:
                # 纯文本提示 + HTML附件
                msg.attach(MIMEText("请查看附件中的转债日报。", 'plain', 'utf-8'))
                if attachment_path and os.path.exists(attachment_path):
                    with open(attachment_path, 'rb') as f:
                        attachment = MIMEBase('application', 'octet-stream')
                        attachment.set_payload(f.read())
                    encoders.encode_base64(attachment)
                    filename_utf8 = ('attachment; filename*="utf-8\'\'%s"'
                                     % os.path.basename(attachment_path).encode('utf-8'))
                    attachment.add_header('Content-Disposition', filename_utf8)
                    msg.attach(attachment)
                    logger.info(f"[SMTP] HTML附件已添加: {os.path.basename(attachment_path)}")

            # 发送邮件
            with smtplib.SMTP_SSL(self.server, self.port) as server:
                server.login(self.user, self.password)
                server.sendmail(self.user, recipients, msg.as_string())
            
            logger.info(f"[SMTP] 日报邮件发送成功，收件人: {', '.join(recipients)}")
            return True

        except Exception as e:
            logger.error(f"[SMTP] 邮件发送失败: {e}")
            return False


def download_json_from_email(config):
    """
    从邮箱下载JSON行情数据（便捷函数）
    
    Returns:
        str: JSON文件路径，失败返回空字符串
    """
    downloader = EmailDownloader(
        config.IMAP_SERVER,
        config.IMAP_PORT,
        config.IMAP_USER,
        config.IMAP_PASSWORD
    )
    
    json_path = ""
    try:
        if not downloader.connect():
            return ""
        
        # 搜索邮件
        msg_ids = downloader.find_json_mail(
            config.JSON_MAIL_SUBJECT_KEYWORD,
            config.JSON_MAIL_SENDER,
            config.MAIL_SEARCH_HOURS
        )
        
        if not msg_ids:
            logger.warning("[下载] 未找到JSON行情数据邮件")
            return ""
        
        # 下载最新的一封邮件附件
        latest_msg_id = msg_ids[-1]
        json_path = downloader.download_attachment(
            latest_msg_id,
            config.JSON_DOWNLOAD_DIR,
            config.JSON_ATTACHMENT_NAME_PATTERN
        )
        
        # 删除已处理的邮件（如果配置启用）
        if config.DELETE_PROCESSED_MAIL and json_path:
            downloader.delete_mail(latest_msg_id)
    
    finally:
        downloader.disconnect()
    
    return json_path


def send_daily_report(config, html_content, attachment_path=None):
    """
    发送日报邮件（便捷函数）
    
    Returns:
        bool: 发送是否成功
    """
    sender = EmailSender(
        config.SMTP_SERVER,
        config.SMTP_PORT,
        config.SMTP_USER,
        config.SMTP_PASSWORD,
        config.SMTP_SENDER_NAME
    )
    
    # 生成邮件主题
    today = datetime.now().strftime("%Y-%m-%d")
    subject = f"qeubee转债日报 | {today} | 收盘复盘"
    
    # 如果没有指定附件路径，则不附加
    if attachment_path is None:
        attachment_path = ""
    
    return sender.send_report(
        config.DAILY_REPORT_RECIPIENTS,
        subject,
        html_content,
        attachment_path if os.path.exists(attachment_path) else None,
        config.SEND_HTML_INLINE
    )
