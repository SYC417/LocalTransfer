#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TCP客户端 - 连接到其他设备
"""

import socket
import threading
import json
import struct
from typing import Callable, Optional
from src.utils.logger import setup_logger

logger = setup_logger("TCPClient")

class TCPClient:
    """TCP客户端"""
    
    def __init__(self, on_message: Callable = None, on_connection: Callable = None):
        """
        初始化TCP客户端
        
        Args:
            on_message: 消息处理回调函数
            on_connection: 连接状态回调函数
        """
        self.on_message = on_message
        self.on_connection = on_connection
        
        self.socket: Optional[socket.socket] = None
        self.connected = False
        self.receive_thread: Optional[threading.Thread] = None
        self.lock = threading.Lock()
    
    def connect(self, host: str, port: int, timeout: int = 10) -> bool:
        """
        连接到服务器
        
        Args:
            host: 服务器地址
            port: 服务器端口
            timeout: 连接超时时间
        
        Returns:
            是否连接成功
        """
        if self.connected:
            self.disconnect()
        
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(timeout)
            self.socket.connect((host, port))
            
            self.connected = True
            
            # 启动接收线程
            self.receive_thread = threading.Thread(
                target=self._receive_loop,
                daemon=True
            )
            self.receive_thread.start()
            
            if self.on_connection:
                self.on_connection(True)
            
            logger.info(f"已连接到 {host}:{port}")
            return True
        
        except Exception as e:
            logger.error(f"连接失败: {e}")
            self.connected = False
            if self.socket:
                try:
                    self.socket.close()
                except:
                    pass
                self.socket = None
            
            if self.on_connection:
                self.on_connection(False)
            
            return False
    
    def disconnect(self):
        """断开连接"""
        self.connected = False
        
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
            self.socket = None
        
        if self.on_connection:
            self.on_connection(False)
        
        logger.info("连接已断开")
    
    def _receive_loop(self):
        """接收消息循环"""
        try:
            while self.connected and self.socket:
                # 接收消息长度
                length_data = self._recv_all(4)
                if not length_data:
                    break
                
                message_length = struct.unpack('>I', length_data)[0]
                
                # 接收消息内容
                message_data = self._recv_all(message_length)
                if not message_data:
                    break
                
                try:
                    message = json.loads(message_data.decode('utf-8'))
                    
                    if self.on_message:
                        self.on_message(message)
                
                except json.JSONDecodeError as e:
                    logger.error(f"消息解析错误: {e}")
        
        except Exception as e:
            if self.connected:
                logger.debug(f"接收消息错误: {e}")
        finally:
            self.connected = False
    
    def _recv_all(self, length: int) -> bytes:
        """接收指定长度的数据"""
        if not self.socket:
            return b''
        
        data = b''
        while len(data) < length:
            try:
                chunk = self.socket.recv(length - len(data))
                if not chunk:
                    return b''
                data += chunk
            except socket.timeout:
                continue
            except Exception as e:
                logger.debug(f"接收数据错误: {e}")
                return b''
        return data
    
    def send_message(self, message: dict) -> bool:
        """
        发送消息
        
        Args:
            message: 消息字典
        
        Returns:
            是否发送成功
        """
        if not self.connected or not self.socket:
            return False
        
        try:
            with self.lock:
                message_json = json.dumps(message, ensure_ascii=False).encode('utf-8')
                message_length = len(message_json)
                
                # 发送消息长度
                self.socket.sendall(struct.pack('>I', message_length))
                # 发送消息内容
                self.socket.sendall(message_json)
            
            return True
        
        except Exception as e:
            logger.error(f"发送消息失败: {e}")
            self.connected = False
            return False
    
    def is_connected(self) -> bool:
        """检查是否已连接"""
        return self.connected and self.socket is not None
