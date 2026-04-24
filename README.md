# qeubee 转债日报自动化脚本

> 从邮箱自动下载JSON行情数据，生成高保真HTML日报，并发送至指定邮箱。

---

## 功能概览

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   从邮箱下载     │ --> │  生成HTML日报   │ --> │  发送日报邮件   │
│  JSON行情数据   │     │  (qeubee风格)  │     │  (HTML内嵌)    │
└─────────────────┘     └─────────────────┘     └─────────────────┘
    Step 1                 Step 2                  Step 3
```

---

## 文件结构

```
auto_report/
├── auto_cb_daily_report.py    # 主脚本（命令行入口）
├── config.py                  # 配置文件（需手动填写）
├── email_handler.py           # 邮件处理模块（IMAP/SMTP）
├── report_generator.py        # 日报HTML生成模块
├── README.md                  # 本说明文档
├── downloads/                 # JSON数据下载目录（自动创建）
├── output/                    # HTML日报输出目录（自动创建）
└── logs/                      # 日志目录（自动创建）
```

---

## 快速开始

### 第一步：填写配置文件

编辑 `config.py`，填写您的邮箱信息和时间配置：

```python
# === IMAP 收件配置（下载JSON）===
IMAP_SERVER = "imap.qiye.aliyun.com"       # 您的IMAP服务器
IMAP_PORT = 993
IMAP_USER = "your_email@company.com"       # 收件邮箱
IMAP_PASSWORD = "your_password"            # 密码或授权码

# === SMTP 发件配置（发送日报）===
SMTP_SERVER = "smtp.qiye.aliyun.com"       # 您的SMTP服务器
SMTP_PORT = 465
SMTP_USER = "your_email@company.com"       # 发件邮箱
SMTP_PASSWORD = "your_password"            # 密码或授权码

# === 日报收件人 ===
DAILY_REPORT_RECIPIENTS = [
    "boss@company.com",
    "team@company.com",
]
```

### 第二步：安装依赖

脚本使用Python标准库，无需额外安装第三方包。但需要确保Python版本 >= 3.7。

```bash
python3 --version   # 确认Python版本
```

### 第三步：运行脚本

```bash
# 完整流程（下载JSON + 生成日报 + 发送邮件）
python auto_cb_daily_report.py

# 仅下载JSON
python auto_cb_daily_report.py --download-only

# 仅生成日报（使用已有JSON）
python auto_cb_daily_report.py --generate-only

# 仅发送邮件（使用已有HTML）
python auto_cb_daily_report.py --send-only

# 指定JSON文件直接生成并发送
python auto_cb_daily_report.py --json /path/to/cb_daily_report_2026-04-21.json
```

---

## 配置详解

### 1. 邮箱配置

#### 常见邮箱IMAP/SMTP设置

| 邮箱类型 | IMAP服务器 | SMTP服务器 | 端口 |
|---------|-----------|-----------|------|
| 阿里云企业邮 | imap.qiye.aliyun.com | smtp.qiye.aliyun.com | 993/465 |
| QQ邮箱 | imap.qq.com | smtp.qq.com | 993/465 |
| 163邮箱 | imap.163.com | smtp.163.com | 993/465 |
| Gmail | imap.gmail.com | smtp.gmail.com | 993/465 |
| Outlook | outlook.office365.com | smtp.office365.com | 993/587 |

> 注意：QQ邮箱和163邮箱需要使用授权码而非登录密码。

#### JSON数据邮件识别规则

```python
JSON_MAIL_SUBJECT_KEYWORD = "转债行情数据"   # 邮件主题包含此关键词
JSON_MAIL_SENDER = ""                         # 留空=不限制发件人
JSON_ATTACHMENT_NAME_PATTERN = "cb_daily_report"  # 附件名包含此关键词
```

### 2. 时间配置

```python
DOWNLOAD_JSON_TIME = "15:10"    # 每日15:10下载JSON
GENERATE_REPORT_TIME = "15:35"  # 每日15:35生成并发送日报
```

> 注意：时间配置仅作为参考，实际调度需配合crontab或Windows任务计划。

### 3. 高级配置

| 参数 | 说明 | 默认值 |
|------|------|--------|
| MAX_RETRY | 失败重试次数 | 3 |
| RETRY_INTERVAL | 重试间隔（秒） | 60 |
| MAIL_SEARCH_HOURS | 搜索最近N小时邮件 | 24 |
| DELETE_PROCESSED_MAIL | 是否删除已处理邮件 | False |
| SEND_HTML_INLINE | 邮件正文是否显示日报 | True |

---

## 定时任务设置

### Linux/Mac (crontab)

```bash
# 编辑crontab
crontab -e

# 添加以下行（工作日15:35运行）
35 15 * * 1-5 cd /path/to/auto_report && /usr/bin/python3 auto_cb_daily_report.py >> /path/to/auto_report/logs/cron.log 2>&1
```

### Windows (任务计划程序)

1. 打开"任务计划程序" -> "创建基本任务"
2. 名称：qeubee转债日报
3. 触发器：每天 15:35
4. 操作：启动程序
5. 程序：`C:\Program Files\Python313\python.exe`
6. 参数：`auto_cb_daily_report.py`
7. 起始于：`c:\Users\user\auto_report`

---

## JSON数据格式要求

脚本期望的JSON文件格式如下（与akshare导出的数据格式兼容）：

```json
{
  "market_overview": {
    "zhongzheng_index": {"value": 514.44, "change": -1.84, "change_pct": -0.36},
    "price_median": {"value": 134.49, "change": -0.32, "change_pct": -0.24},
    "premium_median": {"value": 37.97, "change": -0.11, "change_pct": -0.29},
    "turnover": {"value": 134887919564.8, "change": 56263883470.72, "change_pct": 71.60}
  },
  "change_distribution": {
    "summary": {"up_count": 43, "flat_count": 5, "down_count": 642},
    "distribution": [
      {"range": ">5%", "count": 2},
      {"range": "3~5%", "count": 6},
      ...
    ]
  },
  "price_distribution": {
    "total_bonds": 690,
    "distribution": [
      {"range": "<100", "count": 6},
      {"range": "100-110", "count": 18},
      ...
    ]
  },
  "premium_distribution": {
    "distribution": [
      {"range": "负溢价", "count": 13},
      {"range": "0-10%", "count": 21},
      ...
    ]
  },
  "top_gainers": [
    {"sec_shrt_nm": "新港转债", "sec_code": "111013", "clo_prc": 232.91, "change_pct": 11.43}
  ],
  "top_losers": [
    {"sec_shrt_nm": "龙大转债", "sec_code": "128119", "clo_prc": 58.32, "change_pct": -14.62}
  ],
  "turnover_rank": [
    {"sec_shrt_nm": "亿纬转债", "sec_code": "123254", "clo_prc": 175.50, "change_pct": 2.52, "turnover_yi": 42.89}
  ],
  "sector_performance": {
    "top_gainers": [{"sector_nm": "煤炭", "change_pct": 2.80}],
    "top_losers": [{"sector_nm": "社会服务", "change_pct": -4.86}]
  },
  "intraday_chart": [
    {"k_tm": "20260402 09:30", "clo_prc": 515.42}
  ]
}
```

---

## 常见问题

### Q1: 邮件发送失败，提示认证错误？

- 确认邮箱密码/授权码正确
- QQ邮箱和163邮箱需要使用授权码而非登录密码
- 确认SMTP服务器地址和端口正确

### Q2: 找不到JSON附件？

- 检查 `JSON_MAIL_SUBJECT_KEYWORD` 是否与邮件主题匹配
- 检查 `JSON_ATTACHMENT_NAME_PATTERN` 是否与附件文件名匹配
- 检查 `MAIL_SEARCH_HOURS` 是否足够大（覆盖邮件发送时间）

### Q3: 生成的日报中条款公告为空？

- JSON数据中的条款公告需要单独的数据源获取
- 建议：通过akshare的 `bond_cb_redeem` 等接口获取公告数据
- 或手动将公告数据补充到JSON中

### Q4: 如何自定义日报样式？

- 修改 `report_generator.py` 中的HTML模板
- CSS样式定义在 `HTML_TEMPLATE_HEADER` 变量中

---

## 版本历史

| 版本 | 日期 | 说明 |
|------|------|------|
| v1.0 | 2026-04-23 | 初始版本，支持下载/生成/发送全流程 |

---

## 技术支持

如有问题请联系 qeubee 团队。
