#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LocalTransfer - 跨平台本地文件传输和即时通讯程序
主程序入口
"""

import sys
import os
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from src.ui.main_window import MainWindow
from src.core.config_manager import ConfigManager
from src.utils.logger import setup_logger

def main():
    """主函数"""
    # 设置高DPI支持
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    
    app = QApplication(sys.argv)
    app.setApplicationName("LocalTransfer")
    app.setOrganizationName("LocalTransfer")
    
    # 设置应用图标（如果有）
    # app.setWindowIcon(QIcon("resources/icon.png"))
    
    # 初始化日志
    logger = setup_logger()
    logger.info("LocalTransfer 启动")
    
    # 加载配置
    config = ConfigManager()
    
    # 创建主窗口
    window = MainWindow(config)
    window.show()
    
    # 运行应用
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
