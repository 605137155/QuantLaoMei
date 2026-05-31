# 美股盘前盘中涨幅监控系统

实时监控美股盘前盘中涨幅前30的股票，当股票触发特定策略（价格上涨+成交量放大）时发送桌面弹窗提醒。

## 功能特性

- ✅ 实时监控30只美股大盘股
- ✅ 每10秒刷新一次数据
- ✅ 桌面右下角弹窗提醒（20秒自动消失）
- ✅ GUI列表界面，新触发的股票显示在最前面
- ✅ 自定义策略参数（涨幅阈值、成交额阈值）
- ✅ 免费数据源（Finnhub + yfinance）

## 系统要求

- Python 3.9+
- Windows 10/11（桌面通知功能）
- 网络连接

## 安装步骤

### 1. 克隆项目

```bash
git clone https://gitee.com/your-username/QuantLaoMei.git
cd QuantLaoMei
```

### 2. 创建虚拟环境（推荐）

```bash
python -m venv venv
venv\Scripts\activate  # Windows
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置API密钥

1. 访问 [Finnhub](https://finnhub.io/) 注册免费账号
2. 获取API密钥
3. 编辑 `config/config.yaml`，将 `your_finnhub_api_key` 替换为你的API密钥

```yaml
data_sources:
  finnhub:
    api_key: "你的Finnhub API密钥"
```

### 5. 运行程序

```bash
python main.py
```

## 使用说明

1. 启动程序后，会显示GUI界面
2. 点击"开始监控"按钮开始实时监控
3. 当股票触发策略时：
   - 桌面右下角会弹出通知（20秒后自动消失）
   - 触发的股票会显示在GUI表格最前面
4. 可以随时暂停或停止监控

## 策略配置

在 `config/config.yaml` 中可以自定义策略参数：

```yaml
strategies:
  sudden_rise:
    threshold_percent: 3  # 上涨3%触发
    time_window_minutes: 5  # 5分钟内

  volume_surge:
    min_volume_usd: 50000  # 最小成交额5万美金
    volume_multiplier: 2  # 成交量是平均的2倍
```

## 项目结构

```
QuantLaoMei/
├── config/
│   └── config.yaml          # 配置文件
├── logs/                    # 日志文件
├── src/
│   ├── data/
│   │   ├── __init__.py
│   │   └── collector.py     # 数据采集模块
│   ├── strategy/
│   │   ├── __init__.py
│   │   └── engine.py        # 策略引擎模块
│   ├── notification/
│   │   ├── __init__.py
│   │   └── notifier.py      # 通知模块
│   ├── gui/
│   │   ├── __init__.py
│   │   └── main_window.py   # GUI界面
│   └── utils/
│       ├── __init__.py
│       ├── config.py        # 配置工具
│       └── logger.py        # 日志工具
├── main.py                  # 主程序入口
├── requirements.txt         # 依赖包
└── README.md               # 项目说明
```

## 常见问题

### Q: 为什么选择Finnhub作为数据源？

A: Finnhub提供免费的WebSocket实时数据，每分钟60次调用，适合实时监控需求。

### Q: 数据延迟是多少？

A: 使用Finnhub WebSocket，延迟约为秒级。如果使用yfinance作为备用，延迟约为15分钟。

### Q: 如何添加更多股票？

A: 编辑 `config/config.yaml`，在 `symbols` 列表中添加股票代码。

### Q: 桌面通知不显示怎么办？

A: 确保Windows通知权限已开启。可以在"设置 > 系统 > 通知"中检查。

## 许可证

MIT License

## 联系方式

如有问题或建议，请提交Issue或Pull Request。
