#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HTML转高清图片模块
功能：
  1. 使用playwright将HTML日报转换为高清PNG图片
  2. 针对微信分享场景优化（手机屏幕浏览）
"""

import os
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

try:
    from playwright.sync_api import sync_playwright
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    logger.warning("[html2image] playwright未安装，无法生成图片")


class HTML2Image:
    """HTML转高清图片转换器"""

    def __init__(self):
        self.playwright = None
        self.browser = None

    def _init_browser(self):
        """初始化浏览器"""
        if not PLAYWRIGHT_AVAILABLE:
            return False
        try:
            self.playwright = sync_playwright().start()
            self.browser = self.playwright.chromium.launch(headless=True)
            return True
        except Exception as e:
            logger.error(f"[html2image] 浏览器启动失败: {e}")
            return False

    def _cleanup(self):
        """清理浏览器资源"""
        if self.browser:
            try:
                self.browser.close()
            except:
                pass
        if self.playwright:
            try:
                self.playwright.stop()
            except:
                pass

    def generate_image(self, html_path, output_path=None, width=960, scale=2):
        """
        将HTML转换为高清图片

        Args:
            html_path: HTML文件路径
            output_path: 输出图片路径，None则自动生成
            width: 页面宽度（像素）
            scale: 缩放比例（2=200%高清）

        Returns:
            str: 图片路径，失败返回空字符串
        """
        if not PLAYWRIGHT_AVAILABLE:
            logger.error("[html2image] playwright不可用")
            return ""

        if not os.path.exists(html_path):
            logger.error(f"[html2image] HTML文件不存在: {html_path}")
            return ""

        # 自动生成输出路径
        if not output_path:
            html_dir = os.path.dirname(html_path)
            html_name = os.path.splitext(os.path.basename(html_path))[0]
            output_path = os.path.join(html_dir, f"{html_name}.png")

        if not self._init_browser():
            return ""

        try:
            page = self.browser.new_page(viewport={"width": width, "height": 800})

            # 设置设备像素比以实现高清效果
            page.set_viewport_size({"width": width, "height": 800, "device_scale_factor": scale})

            logger.info(f"[html2image] 加载HTML: {html_path}")
            page.goto(f"file:///{html_path.replace(os.sep, '/')}", wait_until="networkidle")

            # 等待内容渲染完成
            page.wait_for_timeout(2000)

            # 计算页面实际高度
            page_height = page.evaluate("document.body.scrollHeight")

            # 设置视口高度为实际内容高度
            page.set_viewport_size({"width": width, "height": page_height, "device_scale_factor": scale})

            # 再次等待渲染
            page.wait_for_timeout(1000)

            logger.info(f"[html2image] 生成图片: {output_path}")
            page.screenshot(path=output_path, full_page=True)

            page.close()
            self._cleanup()

            if os.path.exists(output_path):
                logger.info(f"[html2image] 图片生成成功: {output_path} ({os.path.getsize(output_path)} bytes)")
                return output_path
            else:
                logger.error("[html2image] 图片生成失败")
                return ""

        except Exception as e:
            logger.error(f"[html2image] 生成过程出错: {e}", exc_info=True)
            self._cleanup()
            return ""

    def generate_wechat_image(self, html_path, output_path=None):
        """
        生成适合微信分享的图片（优化手机浏览）

        Args:
            html_path: HTML文件路径
            output_path: 输出图片路径

        Returns:
            str: 图片路径，失败返回空字符串
        """
        # 微信分享图片通常宽度为1080px，高度自适应
        return self.generate_image(html_path, output_path, width=540, scale=3)


def html_to_image(html_path, output_path=None, for_wechat=False):
    """
    便捷函数：将HTML转换为图片

    Args:
        html_path: HTML文件路径
        output_path: 输出图片路径
        for_wechat: 是否为微信分享优化

    Returns:
        str: 图片路径，失败返回空字符串
    """
    converter = HTML2Image()
    if for_wechat:
        return converter.generate_wechat_image(html_path, output_path)
    else:
        return converter.generate_image(html_path, output_path)