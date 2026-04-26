---
name: design-inspiration-collector
description: >
  设计灵感收集器 - 从多个设计平台自动收集图片和内容，保存到 Obsidian 知识库。
  当用户提供设计灵感链接（小红书、Pinterest、Behance等）时使用。
triggers:
  - 设计灵感
  - 收集灵感
  - 灵感收集
  - Pinterest
  - Behance
  - 谷德
  - ArchDaily
  - 小红书
  - 微信公众号
  - 站酷
  - Mooool
  - UI中国
  - 设计派
version: "1.0.0"
version_date: "2026-04-26"
emoji: 🎨
metadata:
  openclaw:
    requires:
      bins:
        - python3
        - curl
      tools:
        - chrome-devtools (可选，用于JS渲染平台)
---

# 🎨 设计灵感收集器 — SKILL.md

> 基于「好Skill的8层架构」构建

---

## L1：边界层 — 适用与不适用

**适用场景：**
- 用户发来设计平台链接（小红书、Pinterest、Behance、ArchDaily、谷德等）
- 需要保存图片+内容到 Obsidian
- 需要建立设计灵感知识库

**不适用场景：**
- 视频内容抓取（本工具只处理图片+文字）
- 需要登录才能访问的内容（Pinterest、部分Behance）
- 大规模批量抓取（建议分批，每次不超过10个链接）

---

## L2：身份层 — 角色切换

本 Skill 在不同阶段切换不同角色：

| 阶段 | 角色 | 职责 |
|------|------|------|
| URL 解析 | 信息检索员 | 检测平台、提取链接 |
| 内容获取 | 网页采集员 | HTTP抓取/JS渲染 |
| 图片筛选 | 视觉过滤员 | 去重、过滤小图/头像 |
| 文件组织 | 档案管理员 | 命名规范、目录归类 |
| 知识沉淀 | 笔记编写员 | 生成 Obsidian 元数据 |

---

## L3：质量标准层 — 什么才算完成得好

**核心质量标准：**
> 「每一份灵感都有据可查、有图可看、结构清晰、可复用」

**验收条件：**
- [ ] URL 正确识别平台
- [ ] 图片成功下载（≥1张）
- [ ] 文件名清理规范（无特殊字符）
- [ ] Obsidian Inbox 笔记包含 frontmatter
- [ ] 图片保存路径正确
- [ ] 无重复下载（同名文件夹检测）

---

## L4：工作流层 — 执行步骤

```
用户输入 → 解析URL+标题 → 检测平台 → 抓取HTML → 提取图片 → 下载图片 → 生成Obsidian笔记 → 完成报告
```

**Step 1：解析输入**
- 从文本中提取 URL（支持短链接 xhslink.com）
- 提取标题（URL前方的文本）

**Step 2：平台检测**
- 小红书（xiaohongshu.com/xhslink.com）
- Pinterest（pinterest.com）
- Behance（behance.net）
- ArchDaily（archdaily.com）
- 谷德（gooood.cn）
- Mooool（mooool.com）
- 微信公众号（mp.weixin.qq.com）

**Step 3：内容获取**
- HTTP 请求（优先）
- 备选：Chrome DevTools（JS渲染平台）
- 备选：firecrawl-browser（云端浏览器）

**Step 4：图片提取**
- BeautifulSoup 解析 HTML
- 平台特定规则过滤（如小红书只取 sns-webpic-qc.xhscdn.com）
- 去重（按 URL 去重）

**Step 5：下载保存**
- 并发下载（6路）
- 保存到 `~/Library/Mobile Documents/iCloud~md~obsidian/Documents/风物志/Inbox/{日期_标题}/`

**Step 6：Obsidian 笔记**
- YAML frontmatter（元数据）
- 内容摘要
- 标签自动生成

---

## L5：硬规则层 — 绝对不能犯

- **不编造内容**：图片URL必须来自实际抓取，不伪造
- **不过度下载**：单次最多50张图片
- **过滤无效图片**：图片大小 < 20KB 视为占位图/缩略图，自动跳过
- **不覆盖已有**：同名文件夹存在时跳过下载
- **不保存无效图片**：图片大小 < 5KB 视为无效，删除
- **不泄露路径**：笔记中保存相对路径而非绝对路径

---

## L6：反模式层 — 常见错误要避免

| 错误模式 | 正确做法 |
|---------|---------|
| 直接请求小红书HTML | 小红书需JS渲染，优先用 xhs CLI 或 Chrome DevTools |
| 下载所有图片（含头像/图标） | 过滤小图（naturalWidth < 100）和非CDN图片 |
| 文件名含特殊字符 | sanitize_filename 清理 |
| 笔记保存到随机位置 | 统一保存到 Obsidian Inbox |
| 单线程下载慢 | 并发6路下载 |

---

## L7：输出模式层 — 交付物类型

本 Skill 产生两类交付物：

### 交付物 A：图片文件夹
```
Inbox/{日期}_{标题}/
├── 图片_1.webp
├── 图片_2.jpg
└── ...
```

### 交付物 B：Obsidian Inbox 笔记
```yaml
---
source: 小红书
url: https://...
date: 2026-04-26
tags: [#设计灵感, #小红书, #关键词]
image_count: 12
project_folder: 2026-04-26_标题
---

# 标题

## 项目信息
- **来源**: 小红书
- **链接**: [来源](url)
- **采集时间**: 2026-04-26
- **图片数量**: 12张

## 内容
[抓取的摘要内容]

## 图片
图片保存在: `Inbox/{project_folder}/`
```

---

## L8：验收+参考库层

### 验收清单（每次执行后检查）
- [ ] URL 平台识别正确
- [ ] 图片数量 ≥ 1
- [ ] 文件夹已创建
- [ ] Obsidian 笔记已生成
- [ ] 标签已提取

### 参考库内容
本 Skill 维护以下参考材料：
- `collect_v5.py` — 主脚本
- `SKILL.md` — 本文档
- `references/PLATFORMS.md` — 各平台抓取差异说明（待创建）

---

## 使用方法

### 命令行
```bash
cd ~/.openclaw/workspace/skills/design/design-inspiration-collector
python3 collect_v5.py "标题 https://url"
python3 collect_v5.py --test   # 测试模式
```

### 在 OpenClaw 中调用
用户发来链接 → Skill 自动识别平台 → 执行收集流程 → 报告完成

---

## 文件结构
```
design-inspiration-collector/
├── SKILL.md              ← 本文件（8层架构文档）
├── collect_v5.py         ← 主脚本
└── references/
    └── PLATFORMS.md     ← 各平台差异说明（待创建）
```

---

*基于「好Skill的8层架构」构建 | 最后更新：2026-04-26*
