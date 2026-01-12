#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TCP服务器 - 处理连接和消息接收
"""

import socket
import threading
import json
import struct
from typing import Callable, Optional
from src.utils.logger import setup_logger

logger = setup_logger("TCPServer")

class TCPServer:
    """TCP服务器"""
    
    def __init__(self, port: int, on_message: Callable = None, on_connection: Callable = None):
        """
        初始化TCP服务器
        
        Args:
            port: 监听端口
            on_message: 消息处理回调函数
            on_connection: 连接处理回调函数
        """
        self.port = port
        self.on_message = on_message
        self.on_connection = on_connection
        
        self.running = False
        self.server_socket: Optional[socket.socket] = None
        self.accept_thread: Optional[threading.Thread] = None
        self.clients: dict = {}  # client_id -> client_info
    
    def start(self):
        """启动服务器"""
        if self.running:
            return
        
        try:
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_socket.bind(('', self.port))
            self.server_socket.listen(10)
            
            self.running = True
            
            self.accept_thread = threading.Thread(
                target=self._accept_loop,
                daemon=True
            )
            self.accept_thread.start()
            
            logger.info(f"TCP服务器已启动 (端口: {self.port})")
        
        except Exception as e:
            logger.error(f"TCP服务器启动失败: {e}")
            raise
    
    def stop(self):
        """停止服务器"""
        self.running = False
        
        # 关闭所有客户端连接
        for client_id, client_info in list(self.clients.items()):
            try:
                client_info['socket'].close()
            except:
                pass
        
        if self.server_socket:
            try:
                self.server_socket.close()
            except:
                pass
        
        logger.info("TCP服务器已停止")
    
    def _accept_loop(self):
        """接受连接循环"""
        while self.running:
            try:
                client_socket, addr = self.server_socket.accept()
                client_id = f"{addr[0]}:{addr[1]}"
                
                logger.info(f"新连接: {client_id}")
                
                # 创建客户端处理线程
                client_thread = threading.Thread(
                    target=self._handle_client,
                    args=(client_socket, addr, client_id),
                    daemon=True
                )
                client_thread.start()
            
            except Exception as e:
                if self.running:
                    logger.error(f"接受连接错误: {e}")
    
    def _handle_client(self, client_socket: socket.socket, addr: tuple, client_id: str):
        """处理客户端连接"""
        self.clients[client_id] = {
            'socket': client_socket,
            'address': addr,
            'thread': threading.current_thread()
        }
        
        if self.on_connection:
            try:
                self.on_connection(client_id, addr, True)
            except Exception as e:
                logger.error(f"连接回调错误: {e}")
        
        try:
            while self.running:
                # 接收消息长度
                length_data = self._recv_all(client_socket, 4)
                if not length_data:
                    break
                
                message_length = struct.unpack('>I', length_data)[0]
                
                # 接收消息内容
                message_data = self._recv_all(client_socket, message_length)
                if not message_data:
                    break
                
                try:
                    message = json.loads(message_data.decode('utf-8'))
                    
                    if self.on_message:
                        self.on_message(client_id, message)
                
                except json.JSONDecodeError as e:
                    logger.error(f"消息解析错误: {e}")
        
        except Exception as e:
            logger.debug(f"客户端 {client_id} 断开: {e}")
        
        finally:
            # 清理客户端
            if client_id in self.clients:
                del self.clients[client_id]
            
            try:
                client_socket.close()
            except:
                pass
            
            if self.on_connection:
                try:
                    self.on_connection(client_id, addr, False)
                except Exception as e:
                    logger.error(f"断开回调错误: {e}")
    
    def _recv_all(self, sock: socket.socket, length: int) -> bytes:
        """接收指定长度的数据"""
        data = b''
        while len(data) < length:
            chunk = sock.recv(length - len(data))
            if not chunk:
                return b''
            data += chunk
        return data
    
    def send_message(self, client_id: str, message: dict) -> bool:
        """
        发送消息到客户端
        
        Args:
            client_id: 客户端ID
            message: 消息字典
        
        Returns:
            是否发送成功
        """
        if client_id not in self.clients:
            return False
        
        try:
            client_socket = self.clients[client_id]['socket']
            message_json = json.dumps(message, ensure_ascii=False).encode('utf-8')
            message_length = len(message_json)
            
            # 发送消息长度
            client_socket.sendall(struct.pack('>I', message_length))
            # 发送消息内容
            client_socket.sendall(message_json)
            
            return True
        
        except Exception as e:
            logger.error(f"发送消息失败: {e}")
            return False
    
    def broadcast_message(self, message: dict):
        """广播消息到所有客户端"""
        for client_id in list(self.clients.keys()):
            self.send_message(client_id, message)
