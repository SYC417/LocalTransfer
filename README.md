# LocalTransfer

跨平台本地文件传输和即时通讯程序

## 项目简介

LocalTransfer 是一个用于在 Windows 和 Linux 系统之间进行文件传输和即时消息通信的本地应用程序。设计风格类似 QQ，提供友好的用户界面和便捷的操作体验。

## 功能特性

- 🔍 自动发现局域网内的设备
- 💬 即时消息通信
- 📁 文件传输（支持断点续传）
- 🎨 类似QQ的用户界面
- 🔒 安全可靠的数据传输
- 🌐 跨平台支持（Windows & Linux）

## 文档

- [需求分析报告](./需求分析报告.md) - 详细的项目需求分析和技术方案

## 项目结构

```
LocalTransfer/
├── main.py                 # 程序入口
├── config.json            # 配置文件
├── requirements.txt       # Python依赖
├── README.md             # 项目说明
├── 需求分析报告.md        # 需求分析文档
├── 使用说明.md           # 使用说明
├── src/                  # 源代码目录
│   ├── core/            # 核心业务逻辑
│   │   ├── config_manager.py      # 配置管理
│   │   ├── device_manager.py      # 设备管理
│   │   ├── message_handler.py     # 消息处理
│   │   ├── file_transfer.py       # 文件传输
│   │   └── file_transfer_service.py # 文件传输服务
│   ├── network/         # 网络通信
│   │   ├── device_discovery.py    # 设备发现
│   │   ├── tcp_server.py          # TCP服务器
│   │   └── tcp_client.py          # TCP客户端
│   ├── ui/              # 用户界面
│   │   └── main_window.py         # 主窗口
│   ├── data/            # 数据存储
│   │   └── database.py            # 数据库管理
│   └── utils/           # 工具模块
│       └── logger.py              # 日志工具
├── data/                # 数据目录（运行时生成）
│   └── localtranfer.db  # SQLite数据库
└── logs/                # 日志目录（运行时生成）
    └── localtranfer_*.log
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 运行程序

```bash
python main.py
```

### 3. 使用程序

1. 程序启动后会自动扫描局域网内的设备
2. 在设备列表中点击设备进行连接
3. 选择设备后可以发送消息或文件

详细使用说明请参考 [使用说明.md](./使用说明.md)

## 技术栈

- **UI框架**: PySide6 (Qt for Python)
- **网络通信**: Python socket (TCP/UDP)
- **数据存储**: SQLite
- **异步处理**: threading

## 核心特性

### 已实现
- ✅ 设备自动发现（UDP广播）
- ✅ TCP连接管理
- ✅ 即时消息通信
- ✅ 基础UI界面（类似QQ风格）
- ✅ 系统托盘支持
- ✅ 配置管理
- ✅ 日志系统

### 开发中
- 🚧 文件传输（多线程并行传输）
- 🚧 断点续传
- 🚧 消息历史记录
- 🚧 文件传输进度显示
- 🚧 设置界面

## 文件传输优化

项目实现了以下文件传输优化方案：

1. **多线程并行传输**：将大文件分割为多个块，使用多线程同时传输，充分利用网络带宽
2. **分块传输**：文件按固定大小分块传输，提高传输可靠性
3. **断点续传**：支持传输中断后从中断点继续传输（开发中）
4. **进度跟踪**：实时显示传输进度、速度和剩余时间

## 开发状态

当前版本：**v0.1.0** (开发中)

## 许可证

待定

## 贡献

欢迎提交Issue和Pull Request！
