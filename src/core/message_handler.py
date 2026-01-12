#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
消息处理器 - 处理各种类型的消息
"""

import json
import time
from enum import Enum
from typing import Dict, Any, Callable, Optional
from src.utils.logger import setup_logger

logger = setup_logger("MessageHandler")

class MessageType(Enum):
    """消息类型"""
    TEXT = "text"  # 文本消息
    FILE_REQUEST = "file_request"  # 文件传输请求
    FILE_ACCEPT = "file_accept"  # 接受文件传输
    FILE_REJECT = "file_reject"  # 拒绝文件传输
    FILE_CHUNK = "file_chunk"  # 文件块
    FILE_COMPLETE = "file_complete"  # 文件传输完成
    HEARTBEAT = "heartbeat"  # 心跳
    SYSTEM = "system"  # 系统消息

class MessageHandler:
    """消息处理器"""
    
    def __init__(self):
        self.handlers: Dict[MessageType, Callable] = {}
        self.on_text_message: Optional[Callable] = None
        self.on_file_request: Optional[Callable] = None
        self.on_file_accept: Optional[Callable] = None
        self.on_file_reject: Optional[Callable] = None
        self.on_file_complete: Optional[Callable] = None
    
    def register_handler(self, message_type: MessageType, handler: Callable):
        """注册消息处理器"""
        self.handlers[message_type] = handler
    
    def handle_message(self, message: Dict[str, Any]):
        """
        处理消息
        
        Args:
            message: 消息字典
        """
        try:
            msg_type = MessageType(message.get("type", ""))
            data = message.get("data", {})
            
            # 调用注册的处理器
            if msg_type in self.handlers:
                self.handlers[msg_type](data)
            
            # 调用特定类型的回调
            if msg_type == MessageType.TEXT and self.on_text_message:
                self.on_text_message(data)
            elif msg_type == MessageType.FILE_REQUEST and self.on_file_request:
                self.on_file_request(data)
            elif msg_type == MessageType.FILE_ACCEPT and self.on_file_accept:
                self.on_file_accept(data)
            elif msg_type == MessageType.FILE_REJECT and self.on_file_reject:
                self.on_file_reject(data)
            elif msg_type == MessageType.FILE_COMPLETE and self.on_file_complete:
                self.on_file_complete(data)
        
        except (ValueError, KeyError) as e:
            logger.error(f"消息处理错误: {e}, 消息: {message}")
    
    @staticmethod
    def create_text_message(text: str, sender: str = "") -> Dict[str, Any]:
        """创建文本消息"""
        return {
            "type": MessageType.TEXT.value,
            "data": {
                "text": text,
                "sender": sender,
                "timestamp": time.time()
            }
        }
    
    @staticmethod
    def create_file_request(file_path: str, file_size: int, file_name: str, 
                           file_id: str = None) -> Dict[str, Any]:
        """创建文件传输请求"""
        import os
        import hashlib
        
        if file_id is None:
            file_id = hashlib.md5(f"{file_path}{time.time()}".encode()).hexdigest()
        
        return {
            "type": MessageType.FILE_REQUEST.value,
            "data": {
                "file_id": file_id,
                "file_name": file_name,
                "file_size": file_size,
                "file_path": file_path,
                "timestamp": time.time()
            }
        }
    
    @staticmethod
    def create_file_accept(file_id: str, save_path: str) -> Dict[str, Any]:
        """创建接受文件消息"""
        return {
            "type": MessageType.FILE_ACCEPT.value,
            "data": {
                "file_id": file_id,
                "save_path": save_path,
                "timestamp": time.time()
            }
        }
    
    @staticmethod
    def create_file_reject(file_id: str, reason: str = "") -> Dict[str, Any]:
        """创建拒绝文件消息"""
        return {
            "type": MessageType.FILE_REJECT.value,
            "data": {
                "file_id": file_id,
                "reason": reason,
                "timestamp": time.time()
            }
        }
    
    @staticmethod
    def create_file_complete(file_id: str, success: bool, message: str = "") -> Dict[str, Any]:
        """创建文件传输完成消息"""
        return {
            "type": MessageType.FILE_COMPLETE.value,
            "data": {
                "file_id": file_id,
                "success": success,
                "message": message,
                "timestamp": time.time()
            }
        }
    
    @staticmethod
    def create_heartbeat() -> Dict[str, Any]:
        """创建心跳消息"""
        return {
            "type": MessageType.HEARTBEAT.value,
            "data": {
                "timestamp": time.time()
            }
        }
    
    @staticmethod
    def create_system_message(message: str) -> Dict[str, Any]:
        """创建系统消息"""
        return {
            "type": MessageType.SYSTEM.value,
            "data": {
                "message": message,
                "timestamp": time.time()
            }
        }
