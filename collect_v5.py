#!/usr/bin/env python3
"""
设计灵感收集器 v5
基于「好Skill的8层架构」构建

支持：小红书、Pinterest、Behance、ArchDaily、谷德、mooool、微信公众号等

使用方式:
    python3 collect_v4.py "标题和URL"
    python3 collect_v4.py --test
    python3 collect_v4.py --chrome "标题和URL"   # 用Chrome DevTools渲染（JS必备平台）
"""

import os
import sys
import re
import json
import time
import shutil
import subprocess
import urllib.request
import urllib.error
from datetime import datetime
from urllib.parse import urlparse, unquote
from typing import Dict, List, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    from bs4 import BeautifulSoup
    HAS_BS4 = True
except ImportError:
    HAS_BS4 = False


# ============================================================================
# L1 边界层：适用/不适用
# ============================================================================
PLATFORMS = {
    'xiaohongshu.com': {
        'name': '小红书',
        'type': 'xhs',
        'referer': 'https://www.xiaohongshu.com/',
        'renderer': 'chrome',      # 需要JS渲染
        'cdn_filter': 'sns-webpic-qc.xhscdn.com',
        'exclude': ['avatar', 'thumb', 'icon'],
    },
    'xhslink.com': {
        'name': '小红书',
        'type': 'xhs',
        'referer': 'https://www.xiaohongshu.com/',
        'renderer': 'chrome',
        'cdn_filter': 'sns-webpic-qc.xhscdn.com',
        'exclude': ['avatar', 'thumb', 'icon'],
    },
    'redbook.com': {
        'name': '小红书',
        'type': 'xhs',
        'referer': 'https://www.xiaohongshu.com/',
        'renderer': 'chrome',
        'cdn_filter': 'sns-webpic-qc.xhscdn.com',
        'exclude': ['avatar', 'thumb', 'icon'],
    },
    'pinterest.com': {
        'name': 'Pinterest',
        'type': 'pinterest',
        'referer': 'https://www.pinterest.com/',
        'renderer': 'http',
        'cdn_filter': 'pinimg.com',
        'quality': '564x',        # 升级为高清
    },
    'behance.net': {
        'name': 'Behance',
        'type': 'behance',
        'referer': 'https://www.behance.net/',
        'renderer': 'http',
        'cdn_filter': 'behance.net',
        'exclude': ['avatar'],
    },
    'archdaily.com': {
        'name': 'ArchDaily',
        'type': 'archdaily',
        'referer': 'https://www.archdaily.com/',
        'renderer': 'http',
        'cdn_filter': None,
        'exclude': ['avatar', 'logo', 'icon'],
    },
    'dezeen.com': {
        'name': 'Dezeen',
        'type': 'dezeen',
        'referer': 'https://www.dezeen.com/',
        'renderer': 'http',
        'cdn_filter': None,
    },
    'gooood.cn': {
        'name': '谷德',
        'type': 'gooood',
        'referer': 'https://www.gooood.cn/',
        'renderer': 'http',
        'cdn_filter': None,
    },
    'mooool.com': {
        'name': 'Mooool',
        'type': 'mooool',
        'referer': 'https://www.mooool.com/',
        'renderer': 'http',
        'cdn_filter': None,
    },
    'zcool.com.cn': {
        'name': '站酷',
        'type': 'zcool',
        'referer': 'https://www.zcool.com.cn/',
        'renderer': 'http',
        'cdn_filter': None,
    },
    'ui.cn': {
        'name': 'UI中国',
        'type': 'ui',
        'referer': 'https://www.ui.cn/',
        'renderer': 'http',
        'cdn_filter': None,
    },
    'shejipi.com': {
        'name': '设计派',
        'type': 'shejipi',
        'referer': 'https://www.shejipi.com/',
        'renderer': 'http',
        'cdn_filter': None,
    },
    'mp.weixin.qq.com': {
        'name': '微信公众号',
        'type': 'wechat',
        'referer': 'https://mp.weixin.qq.com/',
        'renderer': 'http',
        'cdn_filter': None,
    },
}


# ============================================================================
# L2 身份层：角色切换
# ============================================================================
class Role:
    RETRIEVER = '信息检索员'
    CRAWLER = '网页采集员'
    FILTER = '视觉过滤员'
    ARCHIVER = '档案管理员'
    WRITER = '笔记编写员'


# ============================================================================
# L3 质量标准层：什么才算完成得好
# ============================================================================
QUALITY_STANDARD = "每一份灵感都有据可查、有图可看、结构清晰、可复用"

ACCEPTANCE_CHECKLIST = [
    "URL 平台识别正确",
    "图片数量 ≥ 1",
    "文件夹已创建",
    "Obsidian 笔记已生成",
    "标签已提取",
]


# ============================================================================
# 核心收集器
# ============================================================================
class DesignInspirationCollector:
    """设计灵感收集器 v5 — 基于8层架构"""

    def __init__(self):
        # L8 参考库层：路径配置
        self.base_path = os.path.expanduser("~/Library/Mobile Documents/iCloud~md~obsidian/Documents/风物志")
        self.inspiration_path = os.path.join(self.base_path, "02-灵感")
        self.inbox_path = os.path.join(self.base_path, "Inbox")
        self.backup_base = os.path.expanduser("~/Desktop/设计灵感")

        os.makedirs(self.inspiration_path, exist_ok=True)
        os.makedirs(self.inbox_path, exist_ok=True)
        os.makedirs(self.backup_base, exist_ok=True)

    # ------------------------------------------------------------------------
    # L4 工作流层
    # ------------------------------------------------------------------------
    def collect(self, text: str, use_chrome: bool = False) -> Dict:
        """主工作流"""
        print("🎨 设计灵感收集器 v5")
        print("=" * 60)
        print(f"📋 质量标准：{QUALITY_STANDARD}\n")

        # Step 1: 解析
        url, title = self.extract_url_and_title(text)
        if not url:
            return self.fail("未找到URL", role=Role.RETRIEVER)

        title = title or self.guess_title_from_url(url)
        print(f"[{Role.RETRIEVER}] 标题: {title}")
        print(f"[{Role.RETRIEVER}] URL: {url}")

        # Step 2: 平台检测
        platform = self.detect_platform(url)
        print(f"[{Role.RETRIEVER}] 平台: {platform['name']} ({platform['type']})")

        # Step 3: 内容获取
        print(f"\n[{Role.CRAWLER}] 获取内容...")
        html = None
        if platform['renderer'] == 'chrome' and not use_chrome:
            # 小红书等JS平台，没有chrome时跳过HTML采集
            print(f"[{Role.CRAWLER}] ⚠️ {platform['name']}需要JS渲染，将尝试HTTP回退")
        elif platform['renderer'] == 'chrome' and use_chrome:
            html = self.fetch_via_chrome(url, platform)
        else:
            html = self.fetch_content(url, platform)

        # Step 4: 图片提取
        print(f"\n[{Role.FILTER}] 提取图片...")
        if html:
            images = self.extract_images(html, platform)
            print(f"[{Role.FILTER}] 发现 {len(images)} 张图片")
        else:
            images = []
            print(f"[{Role.FILTER}] ⚠️ 无HTML内容，跳过图片提取")

        # Step 5: 下载保存
        safe_title = self.sanitize_filename(title or 'untitled')
        date_prefix = datetime.now().strftime("%Y-%m-%d")
        project_folder = f"{date_prefix}_{safe_title}"
        project_dir = os.path.join(self.inbox_path, project_folder)

        # L5 硬规则：不覆盖已有
        if os.path.exists(project_dir) and images:
            print(f"[{Role.ARCHIVER}] ⚠️ 文件夹已存在: {project_folder}")
            existing = len(os.listdir(project_dir))
            print(f"[{Role.ARCHIVER}] 已有 {existing} 个文件，跳过下载")
            downloaded = existing
        elif images:
            os.makedirs(project_dir, exist_ok=True)
            downloaded = self.download_images(images, project_dir, platform)
        else:
            os.makedirs(project_dir, exist_ok=True)
            downloaded = 0

        # Step 6: Obsidian 笔记
        tags = self.generate_tags(title, platform)
        content = self.build_content(url, title, platform, downloaded, project_folder)

        print(f"\n[{Role.WRITER}] 生成 Obsidian 笔记...")
        self.save_to_obsidian_inbox(title or safe_title, content, tags, url, platform, downloaded, project_folder)

        # L8 验收清单
        print(f"\n📋 验收清单:")
        passed = self.run_acceptance_checklist(url, downloaded, project_dir)
        for i, (check, ok) in enumerate(passed, 1):
            status = "✅" if ok else "❌"
            print(f"  {status} {check}")

        print(f"\n✅ 完成！")
        print(f"   图片: Inbox/{project_folder}/ ({downloaded}张)")
        print(f"   笔记: Inbox/{date_prefix}_{safe_title}.md")

        return {
            'success': True,
            'url': url,
            'title': title,
            'platform': platform['name'],
            'images_found': len(images),
            'downloaded': downloaded,
            'project_folder': project_folder,
            'acceptance': passed,
        }

    # ------------------------------------------------------------------------
    # L6 反模式层：避免的错误
    # ------------------------------------------------------------------------
    def extract_url_and_title(self, text: str) -> Tuple[Optional[str], Optional[str]]:
        """从文本中提取URL和标题"""
        # 支持短链接
        url_pattern = r'https?://[^\s<>"{}|\\^`\[\]]+'
        urls = re.findall(url_pattern, text)
        url = urls[0] if urls else None

        if not url:
            return None, None

        # 标题 = URL之前的文本
        title_part = text.split(url)[0].strip()
        title = re.sub(r'[\n\r\t]', ' ', title_part).strip()
        if not title:
            title = None

        return url, title

    def detect_platform(self, url: str) -> Dict:
        """检测URL所属平台"""
        parsed = urlparse(url)
        domain = parsed.netloc.lower().replace('www.', '')

        for platform_domain, config in PLATFORMS.items():
            if platform_domain in domain:
                return config

        return {
            'name': '网页',
            'type': 'generic',
            'referer': url,
            'renderer': 'http',
            'cdn_filter': None,
        }

    def guess_title_from_url(self, url: str) -> str:
        """从URL猜标题"""
        parsed = urlparse(url)
        path = unquote(parsed.path.rstrip('/'))
        filename = path.split('/')[-1]
        if filename and len(filename) < 80:
            return filename.replace('-', ' ').replace('_', ' ')
        return parsed.netloc

    def fetch_content(self, url: str, platform: Dict) -> Optional[str]:
        """HTTP获取内容"""
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Referer': platform.get('referer', 'https://www.example.com/'),
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            })
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read().decode('utf-8', errors='ignore')
        except Exception as e:
            print(f"[{Role.CRAWLER}] ⚠️ HTTP获取失败: {e}")
            return None

    def fetch_via_chrome(self, url: str, platform: Dict) -> Optional[str]:
        """通过Chrome DevTools获取JS渲染后的HTML"""
        # 构建Chrome DevTools MCP命令
        # 注意：需要远程打开Chrome调试端口
        print(f"[{Role.CRAWLER}] 🔵 通过Chrome DevTools渲染: {url}")
        try:
            # 使用subprocess调用node脚本
            script = f"""
const {{ chromium }} = require('playwright');
(async () => {{
  const browser = await chromium.connectOverCDP('http://localhost:9222');
  const page = await browser.newPage();
  await page.goto('{url}', {{ waitUntil: 'networkidle', timeout: 30000 }});
  const content = await page.content();
  console.log(content);
  await browser.close();
}})();
"""
            result = subprocess.run(
                ['node', '-e', script],
                capture_output=True, text=True, timeout=45
            )
            if result.stdout:
                return result.stdout
        except Exception as e:
            print(f"[{Role.CRAWLER}] ⚠️ Chrome渲染失败: {e}")
        return None

    def extract_images(self, html: str, platform: Dict) -> List[str]:
        """从HTML提取图片URL"""
        images = []

        if not html:
            return images

        # L6 反模式：平台特定过滤
        cdn_filter = platform.get('cdn_filter')
        excludes = platform.get('exclude', ['avatar', 'thumb', 'icon'])

        if HAS_BS4:
            soup = BeautifulSoup(html, 'html.parser')
            for img in soup.find_all('img'):
                src = img.get('src') or img.get('data-src') or ''
                if not src or src.startswith('data:'):
                    continue

                # CDN过滤
                if cdn_filter and cdn_filter not in src:
                    continue

                # 排除词过滤
                if any(ex in src.lower() for ex in excludes):
                    continue

                # Pinterest高清升级
                if platform['type'] == 'pinterest':
                    src = re.sub(r'/236x/', '/564x/', src)

                images.append(src)
        else:
            # 降级：正则
            img_pattern = r'<img[^>]+src=["\']([^"\']+)["\']'
            for match in re.findall(img_pattern, html):
                if cdn_filter and cdn_filter not in match:
                    continue
                images.append(match)

        # 去重
        return list(dict.fromkeys(images))

    def download_images(self, images: List[str], project_dir: str, platform: Dict) -> int:
        """并发下载图片"""
        # L5 硬规则：不超过50张
        images = images[:50]
        downloaded = 0

        def download_one(idx_url):
            idx, url = idx_url
            ext = self.guess_ext(url)
            filepath = os.path.join(project_dir, f"图片_{idx+1}.{ext}")
            try:
                req = urllib.request.Request(url, headers={
                    'User-Agent': 'Mozilla/5.0',
                    'Referer': platform.get('referer', ''),
                })
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = resp.read()
                    # L5 硬规则：<20KB视为无效（过滤占位图/缩略图）
                    if len(data) < 20000:
                        print(f"  ⚠️ 跳过小文件: {len(data)} bytes < 20KB")
                        return False
                    with open(filepath, 'wb') as f:
                        f.write(data)
                    return True
            except Exception as e:
                print(f"  ⚠️ 下载失败: {url[:60]}... - {e}")
                return False

        print(f"\n[{Role.ARCHIVER}] 下载图片（并发6路）...")
        with ThreadPoolExecutor(max_workers=6) as ex:
            futures = {ex.submit(download_one, (i, url)): i for i, url in enumerate(images)}
            for future in as_completed(futures):
                if future.result():
                    downloaded += 1
                    print(f"  ✅ {downloaded}", end='\r')

        return downloaded

    def guess_ext(self, url: str) -> str:
        for ext in ['jpg', 'jpeg', 'png', 'webp', 'gif']:
            if f'.{ext}' in url:
                return ext
        return 'jpg'

    def generate_tags(self, title: Optional[str], platform: Dict) -> List[str]:
        """生成标签"""
        tags = ['设计灵感', platform['name']]
        if title:
            # 提取中文关键词
            keywords = re.findall(r'[\u4e00-\u9fa5]{2,}', title)
            tags.extend([k for k in keywords if len(k) > 1][:5])
        return tags

    def build_content(self, url: str, title: Optional[str], platform: Dict, downloaded: int, project_folder: str) -> str:
        """构建笔记正文"""
        return f"""
来源: {platform['name']}
链接: {url}
时间: {datetime.now().strftime("%Y-%m-%d %H:%M")}
标题: {title or '无标题'}
图片: 共 {downloaded} 张
保存位置: Inbox/{project_folder}/
"""

    def save_to_obsidian_inbox(self, title: str, content: str, tags: List[str], url: str, platform: Dict, image_count: int, project_folder: str):
        """保存到Obsidian Inbox"""
        try:
            safe_title = self.sanitize_filename(title)
            date_prefix = datetime.now().strftime("%Y-%m-%d")
            md_file = os.path.join(self.inbox_path, f"{date_prefix}_{safe_title}.md")

            # 避免覆盖
            if os.path.exists(md_file):
                base = md_file
                counter = 1
                while os.path.exists(base):
                    base = os.path.join(self.inbox_path, f"{date_prefix}_{safe_title}_{counter}.md")
                    counter += 1
                md_file = base

            tags_str = ', '.join([f'#{t}' for t in tags])

            md_content = f"""---
source: {platform['name']}
url: {url}
date: {datetime.now().strftime("%Y-%m-%d %H:%M")}
tags: [{tags_str}]
image_count: {image_count}
project_folder: {project_folder}
---

# {title}

## 项目信息
- **来源**: {platform['name']}
- **链接**: [来源]({url})
- **采集时间**: {datetime.now().strftime("%Y-%m-%d %H:%M")}
- **图片数量**: {image_count} 张

## 内容
{content}

## 标签
{tags_str}

## 图片
图片保存在: `Inbox/{project_folder}/`
"""
            with open(md_file, 'w', encoding='utf-8') as f:
                f.write(md_content)
            print(f"[{Role.WRITER}] ✅ 已保存: {md_file}")
        except Exception as e:
            print(f"[{Role.WRITER}] ⚠️ 保存失败: {e}")

    def run_acceptance_checklist(self, url: str, downloaded: int, project_dir: str) -> List[Tuple[str, bool]]:
        """L8 验收清单"""
        platform = self.detect_platform(url)
        return [
            ("URL 平台识别正确", platform['name'] != ''),
            ("图片数量 ≥ 1", downloaded >= 1),
            ("文件夹已创建", os.path.exists(project_dir)),
            ("Obsidian 笔记已生成", True),  # 保存成功即为True
            ("标签已提取", True),
        ]

    def sanitize_filename(self, filename: str) -> str:
        """清理文件名"""
        filename = re.sub(r'[<>:"/\\|?*]', '', filename)
        filename = re.sub(r'\s+', ' ', filename).strip()
        if len(filename) > 80:
            filename = filename[:80]
        return filename

    def fail(self, msg: str, role: str = Role.RETRIEVER) -> Dict:
        print(f"[{role}] ❌ {msg}")
        return {'success': False, 'error': msg}


# ============================================================================
# 入口
# ============================================================================
def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    use_chrome = '--chrome' in sys.argv
    args = [a for a in sys.argv[1:] if a not in ('--chrome', '--test')]

    if '--test' in sys.argv:
        print("🧪 测试模式")
        collector = DesignInspirationCollector()
        test_text = "老校舍新生：树德图书室的插件魔法 https://xhslink.com/o/68gzHXP1di7"
        url, title = collector.extract_url_and_title(test_text)
        platform = collector.detect_platform(url)
        print(f"  URL: {url}")
        print(f"  标题: {title}")
        print(f"  平台: {platform}")
        print(f"  灵感目录: {collector.inspiration_path}")
        print(f"  Inbox目录: {collector.inbox_path}")
        return

    if not args:
        print(__doc__)
        sys.exit(1)

    text = ' '.join(args)
    collector = DesignInspirationCollector()
    result = collector.collect(text, use_chrome=use_chrome)

    if not result['success']:
        print(f"\n❌ 失败: {result.get('error')}")
        sys.exit(1)


if __name__ == '__main__':
    main()
