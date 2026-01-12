#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
设备管理器 - 管理连接的设备
"""

import threading
from typing import Dict, Optional, Callable
from dataclasses import dataclass
from src.network.device_discovery import DeviceInfo
from src.network.tcp_client import TCPClient
from src.network.tcp_server import TCPServer
from src.core.message_handler import MessageHandler
from src.utils.logger import setup_logger

logger = setup_logger("DeviceManager")

@dataclass
class ConnectedDevice:
    """已连接的设备"""
    device_info: DeviceInfo
    client: Optional[TCPClient]
    server_client_id: Optional[str]
    message_handler: MessageHandler
    connected: bool
    
    def get_id(self) -> str:
        """获取设备ID"""
        return f"{self.device_info.ip}:{self.device_info.port}"

class DeviceManager:
    """设备管理器"""
    
    def __init__(self, device_name: str, tcp_port: int, discovery_port: int = None):
        """
        初始化设备管理器
        
        Args:
            device_name: 设备名称
            tcp_port: TCP端口
            discovery_port: UDP发现端口
        """
        self.device_name = device_name
        self.tcp_port = tcp_port
        self.discovery_port = discovery_port
        
        # 设备发现
        from src.network.device_discovery import DeviceDiscovery
        self.discovery = DeviceDiscovery(device_name, tcp_port, discovery_port)
        self.discovery.on_device_found = self._on_device_found
        self.discovery.on_device_lost = self._on_device_lost
        
        # TCP服务器
        self.tcp_server = TCPServer(
            tcp_port,
            on_message=self._on_server_message,
            on_connection=self._on_server_connection
        )
        
        # 已连接的设备
        self.connected_devices: Dict[str, ConnectedDevice] = {}
        self.lock = threading.Lock()
        
        # 回调函数
        self.on_device_connected: Optional[Callable[[DeviceInfo], None]] = None
        self.on_device_disconnected: Optional[Callable[[DeviceInfo], None]] = None
        self.on_message_received: Optional[Callable[[str, dict], None]] = None
    
    def start(self):
        """启动设备管理器"""
        self.discovery.start()
        self.tcp_server.start()
        logger.info("设备管理器已启动")
    
    def stop(self):
        """停止设备管理器"""
        # 断开所有连接
        for device_id, device in list(self.connected_devices.items()):
            self.disconnect_device(device_id)
        
        self.discovery.stop()
        self.tcp_server.stop()
        logger.info("设备管理器已停止")
    
    def _on_device_found(self, device_info: DeviceInfo):
        """设备发现回调"""
        logger.info(f"发现设备: {device_info.name} ({device_info.ip}:{device_info.port})")
    
    def _on_device_lost(self, device_info: DeviceInfo):
        """设备丢失回调"""
        device_id = f"{device_info.ip}:{device_info.port}"
        if device_id in self.connected_devices:
            self.disconnect_device(device_id)
    
    def _on_server_message(self, client_id: str, message: dict):
        """服务器收到消息"""
        # 找到对应的设备
        device = None
        with self.lock:
            for dev in self.connected_devices.values():
                if dev.server_client_id == client_id:
                    device = dev
                    break
        
        if device:
            device.message_handler.handle_message(message)
            if self.on_message_received:
                self.on_message_received(device.get_id(), message)
    
    def _on_server_connection(self, client_id: str, addr: tuple, connected: bool):
        """服务器连接状态变化"""
        if connected:
            # 新连接，创建设备对象
            device_info = DeviceInfo(
                name="Unknown",
                ip=addr[0],
                port=addr[1],
                os_type="Unknown",
                last_seen=0
            )
            
            device = ConnectedDevice(
                device_info=device_info,
                client=None,
                server_client_id=client_id,
                message_handler=MessageHandler(),
                connected=True
            )
            
            device_id = device.get_id()
            with self.lock:
                self.connected_devices[device_id] = device
            
            if self.on_device_connected:
                self.on_device_connected(device_info)
        else:
            # 断开连接
            device_id = f"{addr[0]}:{addr[1]}"
            self.disconnect_device(device_id)
    
    def connect_to_device(self, device_info: DeviceInfo) -> bool:
        """
        连接到设备
        
        Args:
            device_info: 设备信息
        
        Returns:
            是否连接成功
        """
        device_id = f"{device_info.ip}:{device_info.port}"
        
        with self.lock:
            existing_device = self.connected_devices.get(device_id)
        
        if existing_device and existing_device.connected:
            logger.info(f"设备已连接: {device_id}")
            return True
        
        # 创建TCP客户端
        client = TCPClient(
            on_message=self._on_client_message,
            on_connection=self._on_client_connection
        )
        
        # 连接
        if not client.connect(device_info.ip, device_info.port):
            return False
        
        # 创建设备对象
        device = ConnectedDevice(
            device_info=device_info,
            client=client,
            server_client_id=None,
            message_handler=MessageHandler(),
            connected=True
        )
        
        device_id = device.get_id()
        with self.lock:
            self.connected_devices[device_id] = device
        
        if self.on_device_connected:
            self.on_device_connected(device_info)
        
        logger.info(f"已连接到设备: {device_id}")
        return True
    
    def _on_client_message(self, message: dict):
        """客户端收到消息"""
        # 找到对应的设备
        device = None
        with self.lock:
            for dev in self.connected_devices.values():
                if dev.client and dev.client.is_connected():
                    device = dev
                    break
        
        if device:
            device.message_handler.handle_message(message)
            if self.on_message_received:
                self.on_message_received(device.get_id(), message)
    
    def _on_client_connection(self, connected: bool):
        """客户端连接状态变化"""
        if not connected:
            # 找到对应的设备并断开
            device_id = None
            with self.lock:
                for did, device in list(self.connected_devices.items()):
                    if device.client and not device.client.is_connected():
                        device_id = did
                        break
            
            if device_id:
                self.disconnect_device(device_id)
    
    def disconnect_device(self, device_id: str):
        """断开设备连接"""
        with self.lock:
            if device_id not in self.connected_devices:
                return
            
            device = self.connected_devices[device_id]
            
            if device.client:
                device.client.disconnect()
            
            device.connected = False
            del self.connected_devices[device_id]
        
        if self.on_device_disconnected:
            device_info = device.device_info
            self.on_device_disconnected(device_info)
        
        logger.info(f"已断开设备: {device_id}")
    
    def send_message(self, device_id: str, message: dict) -> bool:
        """
        发送消息到设备
        
        Args:
            device_id: 设备ID
            message: 消息字典
        
        Returns:
            是否发送成功
        """
        with self.lock:
            if device_id not in self.connected_devices:
                return False
            
            device = self.connected_devices[device_id]
            
            if device.client and device.client.is_connected():
                return device.client.send_message(message)
            elif device.server_client_id:
                return self.tcp_server.send_message(device.server_client_id, message)
        
        return False
    
    def get_connected_devices(self) -> list:
        """获取所有已连接的设备"""
        with self.lock:
            return list(self.connected_devices.values())
    
    def get_discovered_devices(self) -> list:
        """获取所有发现的设备"""
        return self.discovery.get_devices()
