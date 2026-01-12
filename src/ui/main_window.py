#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
主窗口
"""

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QListWidget,
    QTextEdit, QLineEdit, QPushButton, QLabel, QSplitter, QMessageBox,
    QSystemTrayIcon, QMenu, QApplication
)
from PySide6.QtCore import Qt, QThread, Signal, QTimer
from PySide6.QtGui import QIcon, QAction
from typing import Optional
import sys

from src.core.config_manager import ConfigManager
from src.core.device_manager import DeviceManager
from src.core.message_handler import MessageHandler, MessageType
from src.network.device_discovery import DeviceInfo
from src.utils.logger import setup_logger

logger = setup_logger("MainWindow")

class MainWindow(QMainWindow):
    """主窗口"""
    
    def __init__(self, config: ConfigManager):
        """
        初始化主窗口
        
        Args:
            config: 配置管理器
        """
        super().__init__()
        self.config = config
        self.setWindowTitle("LocalTransfer")
        self.setMinimumSize(800, 600)
        
        # 设备管理器
        self.device_manager = DeviceManager(
            device_name=config.get_device_name(),
            tcp_port=config.get_port(),
            discovery_port=config.get_discovery_port()
        )
        self.device_manager.on_device_connected = self._on_device_connected
        self.device_manager.on_device_disconnected = self._on_device_disconnected
        self.device_manager.on_message_received = self._on_message_received
        
        # 当前选中的设备
        self.current_device_id: Optional[str] = None
        
        # 初始化UI
        self._init_ui()
        
        # 启动设备管理器
        self.device_manager.start()
        
        # 定时刷新设备列表
        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self._refresh_device_list)
        self.refresh_timer.start(2000)  # 每2秒刷新一次
        
        # 系统托盘
        self._init_tray()
    
    def _init_ui(self):
        """初始化UI"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        main_layout = QHBoxLayout(central_widget)
        
        # 创建分割器
        splitter = QSplitter(Qt.Horizontal)
        main_layout.addWidget(splitter)
        
        # 左侧：设备列表
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        
        # 设备列表标题
        device_label = QLabel("设备列表")
        device_label.setStyleSheet("font-weight: bold; font-size: 14px; padding: 5px;")
        left_layout.addWidget(device_label)
        
        # 设备列表
        self.device_list = QListWidget()
        self.device_list.itemDoubleClicked.connect(self._on_device_double_clicked)
        self.device_list.itemClicked.connect(self._on_device_clicked)
        left_layout.addWidget(self.device_list)
        
        # 刷新按钮
        refresh_btn = QPushButton("刷新")
        refresh_btn.clicked.connect(self._refresh_device_list)
        left_layout.addWidget(refresh_btn)
        
        splitter.addWidget(left_panel)
        
        # 右侧：聊天区域
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        
        # 当前设备信息
        self.device_info_label = QLabel("未选择设备")
        self.device_info_label.setStyleSheet("font-weight: bold; padding: 5px;")
        right_layout.addWidget(self.device_info_label)
        
        # 消息显示区域
        self.message_display = QTextEdit()
        self.message_display.setReadOnly(True)
        right_layout.addWidget(self.message_display)
        
        # 输入区域
        input_layout = QHBoxLayout()
        
        self.message_input = QLineEdit()
        self.message_input.setPlaceholderText("输入消息...")
        self.message_input.returnPressed.connect(self._send_message)
        input_layout.addWidget(self.message_input)
        
        send_btn = QPushButton("发送")
        send_btn.clicked.connect(self._send_message)
        input_layout.addWidget(send_btn)
        
        file_btn = QPushButton("文件")
        file_btn.clicked.connect(self._send_file)
        input_layout.addWidget(file_btn)
        
        right_layout.addLayout(input_layout)
        
        splitter.addWidget(right_panel)
        
        # 设置分割器比例
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        
        # 菜单栏
        self._init_menu()
    
    def _init_menu(self):
        """初始化菜单栏"""
        menubar = self.menuBar()
        
        # 文件菜单
        file_menu = menubar.addMenu("文件")
        
        exit_action = QAction("退出", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # 设置菜单
        settings_menu = menubar.addMenu("设置")
        
        settings_action = QAction("设置", self)
        settings_action.triggered.connect(self._show_settings)
        settings_menu.addAction(settings_action)
        
        # 帮助菜单
        help_menu = menubar.addMenu("帮助")
        
        about_action = QAction("关于", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
    
    def _init_tray(self):
        """初始化系统托盘"""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        
        self.tray_icon = QSystemTrayIcon(self)
        # self.tray_icon.setIcon(QIcon("resources/icon.png"))
        self.tray_icon.setToolTip("LocalTransfer")
        
        # 托盘菜单
        tray_menu = QMenu()
        
        show_action = QAction("显示", self)
        show_action.triggered.connect(self.show)
        tray_menu.addAction(show_action)
        
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.close)
        tray_menu.addAction(quit_action)
        
        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._tray_activated)
        self.tray_icon.show()
    
    def _tray_activated(self, reason):
        """托盘图标激活"""
        if reason == QSystemTrayIcon.DoubleClick:
            self.show()
            self.raise_()
            self.activateWindow()
    
    def _refresh_device_list(self):
        """刷新设备列表"""
        self.device_list.clear()
        
        # 添加已连接的设备
        connected_devices = self.device_manager.get_connected_devices()
        for device in connected_devices:
            item_text = f"{device.device_info.name} ({device.device_info.ip})"
            self.device_list.addItem(item_text)
            item = self.device_list.item(self.device_list.count() - 1)
            item.setData(Qt.UserRole, device.get_id())
        
        # 添加发现的设备（未连接）
        discovered_devices = self.device_manager.get_discovered_devices()
        for device_info in discovered_devices:
            device_id = f"{device_info.ip}:{device_info.port}"
            # 检查是否已连接
            is_connected = any(
                d.get_id() == device_id 
                for d in connected_devices
            )
            
            if not is_connected:
                item_text = f"{device_info.name} ({device_info.ip}) [未连接]"
                self.device_list.addItem(item_text)
                item = self.device_list.item(self.device_list.count() - 1)
                item.setData(Qt.UserRole, device_id)
                item.setData(Qt.UserRole + 1, device_info)  # 存储设备信息
    
    def _on_device_clicked(self, item):
        """设备列表项点击"""
        device_id = item.data(Qt.UserRole)
        device_info = item.data(Qt.UserRole + 1)
        
        if device_info:  # 未连接的设备
            # 尝试连接
            self._connect_to_device(device_info)
        else:
            # 已连接的设备
            self.current_device_id = device_id
            device = None
            for d in self.device_manager.get_connected_devices():
                if d.get_id() == device_id:
                    device = d
                    break
            
            if device:
                self.device_info_label.setText(
                    f"设备: {device.device_info.name} ({device.device_info.ip})"
                )
                self.message_display.clear()
                # TODO: 加载历史消息
    
    def _on_device_double_clicked(self, item):
        """设备列表项双击"""
        self._on_device_clicked(item)
    
    def _connect_to_device(self, device_info: DeviceInfo):
        """连接到设备"""
        if self.device_manager.connect_to_device(device_info):
            self.current_device_id = f"{device_info.ip}:{device_info.port}"
            self.device_info_label.setText(
                f"设备: {device_info.name} ({device_info.ip})"
            )
            QMessageBox.information(self, "连接成功", f"已连接到 {device_info.name}")
        else:
            QMessageBox.warning(self, "连接失败", f"无法连接到 {device_info.name}")
    
    def _send_message(self):
        """发送消息"""
        if not self.current_device_id:
            QMessageBox.warning(self, "提示", "请先选择设备")
            return
        
        text = self.message_input.text().strip()
        if not text:
            return
        
        # 创建消息
        message = MessageHandler.create_text_message(
            text,
            sender=self.config.get_device_name()
        )
        
        # 发送消息
        if self.device_manager.send_message(self.current_device_id, message):
            # 显示在消息区域
            self._display_message(text, self.config.get_device_name(), True)
            self.message_input.clear()
        else:
            QMessageBox.warning(self, "发送失败", "消息发送失败")
    
    def _send_file(self):
        """发送文件"""
        if not self.current_device_id:
            QMessageBox.warning(self, "提示", "请先选择设备")
            return
        
        from PySide6.QtWidgets import QFileDialog
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择文件",
            "",
            "All Files (*)"
        )
        
        if file_path:
            # TODO: 实现文件传输
            QMessageBox.information(self, "提示", "文件传输功能开发中...")
    
    def _display_message(self, text: str, sender: str, is_self: bool = False):
        """显示消息"""
        alignment = "right" if is_self else "left"
        color = "#0078d4" if is_self else "#333333"
        
        html = f"""
        <div style="text-align: {alignment}; margin: 5px;">
            <div style="background-color: {color}; color: white; padding: 8px; border-radius: 5px; display: inline-block; max-width: 70%;">
                <b>{sender}:</b> {text}
            </div>
        </div>
        """
        
        self.message_display.append(html)
    
    def _on_device_connected(self, device_info: DeviceInfo):
        """设备连接回调"""
        logger.info(f"设备已连接: {device_info.name}")
        self._refresh_device_list()
    
    def _on_device_disconnected(self, device_info: DeviceInfo):
        """设备断开回调"""
        logger.info(f"设备已断开: {device_info.name}")
        if self.current_device_id == f"{device_info.ip}:{device_info.port}":
            self.current_device_id = None
            self.device_info_label.setText("未选择设备")
            self.message_display.clear()
        self._refresh_device_list()
    
    def _on_message_received(self, device_id: str, message: dict):
        """收到消息回调"""
        if device_id != self.current_device_id:
            # 显示通知
            if self.tray_icon:
                self.tray_icon.showMessage(
                    "新消息",
                    f"来自 {device_id} 的新消息",
                    QSystemTrayIcon.Information,
                    2000
                )
            return
        
        # 处理消息
        msg_type = message.get("type")
        data = message.get("data", {})
        
        if msg_type == MessageType.TEXT.value:
            text = data.get("text", "")
            sender = data.get("sender", "Unknown")
            self._display_message(text, sender, False)
    
    def _show_settings(self):
        """显示设置窗口"""
        QMessageBox.information(self, "设置", "设置功能开发中...")
    
    def _show_about(self):
        """显示关于对话框"""
        QMessageBox.about(
            self,
            "关于 LocalTransfer",
            "LocalTransfer v1.0\n\n"
            "跨平台本地文件传输和即时通讯程序\n\n"
            "支持 Windows 和 Linux"
        )
    
    def closeEvent(self, event):
        """关闭事件"""
        if self.config.get("ui.minimize_to_tray", True) and QSystemTrayIcon.isSystemTrayAvailable():
            if self.tray_icon:
                self.hide()
                event.ignore()
                return
        
        # 停止设备管理器
        self.device_manager.stop()
        event.accept()
