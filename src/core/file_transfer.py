#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
文件传输模块 - 支持多线程并行传输和断点续传
"""

import os
import hashlib
import threading
import time
from pathlib import Path
from typing import Callable, Optional, Dict, List
from dataclasses import dataclass
from src.utils.logger import setup_logger

logger = setup_logger("FileTransfer")

@dataclass
class TransferProgress:
    """传输进度"""
    file_id: str
    file_name: str
    total_size: int
    transferred: int
    speed: float  # bytes per second
    elapsed_time: float
    status: str  # "pending", "transferring", "paused", "completed", "failed"
    error: Optional[str] = None

class FileTransfer:
    """文件传输管理器"""
    
    def __init__(self, chunk_size: int = 8192, max_threads: int = 4):
        """
        初始化文件传输管理器
        
        Args:
            chunk_size: 传输块大小（字节）
            max_threads: 最大并行传输线程数
        """
        self.chunk_size = chunk_size
        self.max_threads = max_threads
        
        self.transfers: Dict[str, TransferProgress] = {}
        self.transfer_threads: Dict[str, List[threading.Thread]] = {}
        self.lock = threading.Lock()
        
        self.on_progress: Optional[Callable[[str, TransferProgress], None]] = None
        self.on_complete: Optional[Callable[[str, bool, str], None]] = None
    
    def calculate_file_hash(self, file_path: str) -> str:
        """
        计算文件MD5哈希值
        
        Args:
            file_path: 文件路径
        
        Returns:
            MD5哈希值
        """
        md5 = hashlib.md5()
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b''):
                md5.update(chunk)
        return md5.hexdigest()
    
    def get_file_info(self, file_path: str) -> Dict:
        """
        获取文件信息
        
        Args:
            file_path: 文件路径
        
        Returns:
            文件信息字典
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        stat = path.stat()
        return {
            "name": path.name,
            "size": stat.st_size,
            "path": str(path.absolute()),
            "modified": stat.st_mtime
        }
    
    def split_file_chunks(self, file_size: int, num_threads: int) -> List[tuple]:
        """
        将文件分割为多个块，用于多线程传输
        
        Args:
            file_size: 文件大小
            num_threads: 线程数
        
        Returns:
            块列表，每个元素为 (start_offset, end_offset)
        """
        chunk_size = file_size // num_threads
        chunks = []
        
        for i in range(num_threads):
            start = i * chunk_size
            if i == num_threads - 1:
                end = file_size  # 最后一个块包含剩余部分
            else:
                end = (i + 1) * chunk_size
            chunks.append((start, end))
        
        return chunks
    
    def read_file_chunk(self, file_path: str, start: int, end: int) -> bytes:
        """
        读取文件块
        
        Args:
            file_path: 文件路径
            start: 起始位置
            end: 结束位置
        
        Returns:
            文件块数据
        """
        with open(file_path, 'rb') as f:
            f.seek(start)
            return f.read(end - start)
    
    def write_file_chunk(self, file_path: str, data: bytes, offset: int):
        """
        写入文件块
        
        Args:
            file_path: 文件路径
            data: 数据
            offset: 偏移量
        """
        # 确保目录存在
        Path(file_path).parent.mkdir(parents=True, exist_ok=True)
        
        with open(file_path, 'r+b') as f:
            f.seek(offset)
            f.write(data)
    
    def create_progress(self, file_id: str, file_name: str, total_size: int) -> TransferProgress:
        """创建传输进度对象"""
        progress = TransferProgress(
            file_id=file_id,
            file_name=file_name,
            total_size=total_size,
            transferred=0,
            speed=0.0,
            elapsed_time=0.0,
            status="pending"
        )
        
        with self.lock:
            self.transfers[file_id] = progress
        
        return progress
    
    def update_progress(self, file_id: str, transferred: int, elapsed_time: float = None):
        """
        更新传输进度
        
        Args:
            file_id: 文件ID
            transferred: 已传输字节数
            elapsed_time: 已用时间（秒），如果为None则自动计算
        """
        with self.lock:
            if file_id not in self.transfers:
                return
            
            progress = self.transfers[file_id]
            progress.transferred = transferred
            
            if elapsed_time is None:
                if not hasattr(progress, 'start_time'):
                    progress.start_time = time.time()
                progress.elapsed_time = time.time() - progress.start_time
            else:
                progress.elapsed_time = elapsed_time
            
            if progress.elapsed_time > 0:
                progress.speed = progress.transferred / progress.elapsed_time
            
            if self.on_progress:
                self.on_progress(file_id, progress)
    
    def set_status(self, file_id: str, status: str, error: str = None):
        """设置传输状态"""
        with self.lock:
            if file_id in self.transfers:
                self.transfers[file_id].status = status
                if error:
                    self.transfers[file_id].error = error
    
    def get_progress(self, file_id: str) -> Optional[TransferProgress]:
        """获取传输进度"""
        with self.lock:
            return self.transfers.get(file_id)
    
    def get_all_progress(self) -> List[TransferProgress]:
        """获取所有传输进度"""
        with self.lock:
            return list(self.transfers.values())
    
    def remove_transfer(self, file_id: str):
        """移除传输记录"""
        with self.lock:
            if file_id in self.transfers:
                del self.transfers[file_id]
            if file_id in self.transfer_threads:
                del self.transfer_threads[file_id]
    
    def pause_transfer(self, file_id: str):
        """暂停传输"""
        self.set_status(file_id, "paused")
    
    def resume_transfer(self, file_id: str):
        """恢复传输"""
        self.set_status(file_id, "transferring")
    
    def cancel_transfer(self, file_id: str):
        """取消传输"""
        self.set_status(file_id, "failed", "已取消")
        # 停止传输线程
        if file_id in self.transfer_threads:
            for thread in self.transfer_threads[file_id]:
                # 线程会在下次检查时退出
                pass
