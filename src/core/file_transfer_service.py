#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件传输服务 - 整合发送和接收功能
"""

import os
import hashlib
import threading
import socket
import struct
import time
from pathlib import Path
from typing import Callable, Optional, Dict
from src.core.file_transfer import FileTransfer, TransferProgress
from src.core.message_handler import MessageHandler, MessageType
from src.utils.logger import setup_logger

logger = setup_logger("FileTransferService")

class FileTransferService:
    """文件传输服务"""
    
    def __init__(self, file_transfer: FileTransfer, send_message_func: Callable,
                 on_transfer_progress: Callable = None, on_transfer_complete: Callable = None):
        """
        初始化文件传输服务
        
        Args:
            file_transfer: 文件传输管理器
            send_message_func: 发送消息的函数
            on_transfer_progress: 传输进度回调
            on_transfer_complete: 传输完成回调
        """
        self.file_transfer = file_transfer
        self.send_message = send_message_func
        self.on_transfer_progress = on_transfer_progress
        self.on_transfer_complete = on_transfer_complete
        
        # 待接收的文件
        self.pending_receives: Dict[str, dict] = {}
        # 正在传输的文件
        self.active_transfers: Dict[str, dict] = {}
        self.lock = threading.Lock()
    
    def send_file(self, device_id: str, file_path: str) -> str:
        """
        发送文件
        
        Args:
            device_id: 目标设备ID
            file_path: 文件路径
        
        Returns:
            文件ID
        """
        try:
            # 获取文件信息
            file_info = self.file_transfer.get_file_info(file_path)
            file_size = file_info["size"]
            file_name = file_info["name"]
            
            # 生成文件ID
            file_id = hashlib.md5(
                f"{file_path}{time.time()}".encode()
            ).hexdigest()
            
            # 创建传输进度
            progress = self.file_transfer.create_progress(
                file_id, file_name, file_size
            )
            progress.status = "pending"
            
            # 发送文件传输请求
            message = MessageHandler.create_file_request(
                file_path, file_size, file_name, file_id
            )
            
            if not self.send_message(device_id, message):
                progress.status = "failed"
                progress.error = "发送请求失败"
                return file_id
            
            # 等待接受响应
            self.active_transfers[file_id] = {
                "device_id": device_id,
                "file_path": file_path,
                "file_size": file_size,
                "file_name": file_name,
                "progress": progress,
                "chunks_sent": set(),
                "thread": None
            }
            
            logger.info(f"文件传输请求已发送: {file_name} ({file_id})")
            return file_id
        
        except Exception as e:
            logger.error(f"发送文件失败: {e}")
            return ""
    
    def handle_file_request(self, device_id: str, data: dict):
        """处理文件传输请求"""
        file_id = data.get("file_id")
        file_name = data.get("file_name")
        file_size = data.get("file_size")
        
        logger.info(f"收到文件传输请求: {file_name} ({file_id})")
        
        # 保存待接收文件信息
        self.pending_receives[file_id] = {
            "device_id": device_id,
            "file_name": file_name,
            "file_size": file_size,
            "timestamp": time.time()
        }
        
        # TODO: 显示确认对话框，这里先自动接受
        self.accept_file(device_id, file_id)
    
    def accept_file(self, device_id: str, file_id: str, save_path: str = None):
        """接受文件传输"""
        if file_id not in self.pending_receives:
            logger.warning(f"文件请求不存在: {file_id}")
            return
        
        file_info = self.pending_receives[file_id]
        file_name = file_info["file_name"]
        file_size = file_info["file_size"]
        
        # 确定保存路径
        if save_path is None:
            from src.core.config_manager import ConfigManager
            config = ConfigManager()
            default_path = config.get_default_save_path()
            if not default_path:
                default_path = os.path.join(os.path.expanduser("~"), "Downloads", "LocalTransfer")
            save_path = os.path.join(default_path, file_name)
        
        # 创建传输进度
        progress = self.file_transfer.create_progress(
            file_id, file_name, file_size
        )
        progress.status = "transferring"
        progress.start_time = time.time()
        
        # 发送接受消息
        message = MessageHandler.create_file_accept(file_id, save_path)
        self.send_message(device_id, message)
        
        # 创建接收任务
        self.active_transfers[file_id] = {
            "device_id": device_id,
            "file_path": save_path,
            "file_size": file_size,
            "file_name": file_name,
            "progress": progress,
            "chunks_received": set(),
            "thread": None
        }
        
        del self.pending_receives[file_id]
        logger.info(f"已接受文件传输: {file_name}")
    
    def reject_file(self, device_id: str, file_id: str, reason: str = ""):
        """拒绝文件传输"""
        if file_id not in self.pending_receives:
            return
        
        message = MessageHandler.create_file_reject(file_id, reason)
        self.send_message(device_id, message)
        
        del self.pending_receives[file_id]
        logger.info(f"已拒绝文件传输: {file_id}")
    
    def handle_file_accept(self, device_id: str, data: dict):
        """处理文件接受响应"""
        file_id = data.get("file_id")
        
        if file_id not in self.active_transfers:
            logger.warning(f"传输不存在: {file_id}")
            return
        
        transfer = self.active_transfers[file_id]
        transfer["progress"].status = "transferring"
        transfer["progress"].start_time = time.time()
        
        # 启动发送线程
        thread = threading.Thread(
            target=self._send_file_thread,
            args=(file_id,),
            daemon=True
        )
        thread.start()
        transfer["thread"] = thread
        
        logger.info(f"开始传输文件: {transfer['file_name']}")
    
    def handle_file_reject(self, device_id: str, data: dict):
        """处理文件拒绝响应"""
        file_id = data.get("file_id")
        reason = data.get("reason", "")
        
        if file_id in self.active_transfers:
            transfer = self.active_transfers[file_id]
            transfer["progress"].status = "failed"
            transfer["progress"].error = f"对方拒绝: {reason}"
            
            if self.on_transfer_complete:
                self.on_transfer_complete(file_id, False, reason)
            
            del self.active_transfers[file_id]
        
        logger.info(f"文件传输被拒绝: {file_id} - {reason}")
    
    def _send_file_thread(self, file_id: str):
        """发送文件线程"""
        if file_id not in self.active_transfers:
            return
        
        transfer = self.active_transfers[file_id]
        file_path = transfer["file_path"]
        file_size = transfer["file_size"]
        device_id = transfer["device_id"]
        
        try:
            # 使用多线程发送
            num_threads = min(self.file_transfer.max_threads, 4)
            chunks = self.file_transfer.split_file_chunks(file_size, num_threads)
            
            threads = []
            for start, end in chunks:
                thread = threading.Thread(
                    target=self._send_chunk_range,
                    args=(file_id, file_path, start, end),
                    daemon=True
                )
                thread.start()
                threads.append(thread)
            
            # 等待所有线程完成
            for thread in threads:
                thread.join()
            
            # 检查是否完成
            if file_id in self.active_transfers:
                transfer = self.active_transfers[file_id]
                if transfer["progress"].transferred >= file_size:
                    # 发送完成消息
                    message = MessageHandler.create_file_complete(file_id, True, "传输完成")
                    self.send_message(device_id, message)
                    
                    transfer["progress"].status = "completed"
                    if self.on_transfer_complete:
                        self.on_transfer_complete(file_id, True, "传输完成")
                    
                    del self.active_transfers[file_id]
        
        except Exception as e:
            logger.error(f"发送文件线程错误: {e}")
            if file_id in self.active_transfers:
                transfer = self.active_transfers[file_id]
                transfer["progress"].status = "failed"
                transfer["progress"].error = str(e)
                
                message = MessageHandler.create_file_complete(file_id, False, str(e))
                self.send_message(device_id, message)
                
                if self.on_transfer_complete:
                    self.on_transfer_complete(file_id, False, str(e))
                
                del self.active_transfers[file_id]
    
    def _send_chunk_range(self, file_id: str, file_path: str, start: int, end: int):
        """发送文件块范围"""
        if file_id not in self.active_transfers:
            return
        
        transfer = self.active_transfers[file_id]
        device_id = transfer["device_id"]
        chunk_size = self.file_transfer.chunk_size
        
        try:
            with open(file_path, 'rb') as f:
                f.seek(start)
                current_pos = start
                
                while current_pos < end and file_id in self.active_transfers:
                    # 读取块
                    read_size = min(chunk_size, end - current_pos)
                    chunk_data = f.read(read_size)
                    
                    if not chunk_data:
                        break
                    
                    # TODO: 通过TCP发送文件块
                    # 这里需要扩展TCP客户端/服务器以支持文件块传输
                    # 暂时跳过实际传输，只更新进度
                    
                    # 更新进度
                    with self.lock:
                        if file_id in self.active_transfers:
                            transfer = self.active_transfers[file_id]
                            transfer["progress"].transferred += len(chunk_data)
                            
                            elapsed = time.time() - transfer["progress"].start_time
                            self.file_transfer.update_progress(
                                file_id,
                                transfer["progress"].transferred,
                                elapsed
                            )
                            
                            if self.on_transfer_progress:
                                self.on_transfer_progress(
                                    file_id,
                                    transfer["progress"]
                                )
                    
                    current_pos += len(chunk_data)
        
        except Exception as e:
            logger.error(f"发送文件块错误: {e}")
