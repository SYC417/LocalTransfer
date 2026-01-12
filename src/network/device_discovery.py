#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
设备发现模块 - 使用UDP广播发现局域网内的设备
"""

import socket
import json
import threading
import time
from typing import Dict, List, Callable, Optional
from dataclasses import dataclass
from src.utils.logger import setup_logger

logger = setup_logger("DeviceDiscovery")

@dataclass
class DeviceInfo:
    """设备信息"""
    name: str
    ip: str
    port: int
    os_type: str
    last_seen: float
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "name": self.name,
            "ip": self.ip,
            "port": self.port,
            "os_type": self.os_type,
            "last_seen": self.last_seen
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'DeviceInfo':
        """从字典创建"""
        return cls(
            name=data.get("name", "Unknown"),
            ip=data.get("ip", ""),
            port=data.get("port", 8888),
            os_type=data.get("os_type", "Unknown"),
            last_seen=data.get("last_seen", time.time())
        )

class DeviceDiscovery:
    """设备发现服务"""
    
    BROADCAST_INTERVAL = 3  # 广播间隔（秒）
    DEVICE_TIMEOUT = 10  # 设备超时时间（秒）
    DISCOVERY_PORT = 8889  # UDP发现端口
    
    def __init__(self, device_name: str, tcp_port: int, discovery_port: int = None):
        """
        初始化设备发现服务
        
        Args:
            device_name: 设备名称
            tcp_port: TCP通信端口
            discovery_port: UDP发现端口
        """
        self.device_name = device_name
        self.tcp_port = tcp_port
        self.discovery_port = discovery_port or self.DISCOVERY_PORT
        
        self.running = False
        self.broadcast_thread: Optional[threading.Thread] = None
        self.listen_thread: Optional[threading.Thread] = None
        
        self.devices: Dict[str, DeviceInfo] = {}  # ip:port -> DeviceInfo
        self.on_device_found: Optional[Callable[[DeviceInfo], None]] = None
        self.on_device_lost: Optional[Callable[[DeviceInfo], None]] = None
        
        self.socket: Optional[socket.socket] = None
        self.lock = threading.Lock()
        
        import platform
        self.os_type = platform.system()
    
    def start(self):
        """启动发现服务"""
        if self.running:
            return
        
        self.running = True
        
        # 启动广播线程
        self.broadcast_thread = threading.Thread(
            target=self._broadcast_loop,
            daemon=True
        )
        self.broadcast_thread.start()
        
        # 启动监听线程
        self.listen_thread = threading.Thread(
            target=self._listen_loop,
            daemon=True
        )
        self.listen_thread.start()
        
        logger.info(f"设备发现服务已启动 (端口: {self.discovery_port})")
    
    def stop(self):
        """停止发现服务"""
        self.running = False
        
        if self.socket:
            try:
                self.socket.close()
            except:
                pass
        
        logger.info("设备发现服务已停止")
    
    def _broadcast_loop(self):
        """广播循环"""
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.settimeout(1.0)
            
            message = {
                "name": self.device_name,
                "port": self.tcp_port,
                "os_type": self.os_type
            }
            message_json = json.dumps(message).encode('utf-8')
            
            while self.running:
                try:
                    # 广播到局域网
                    broadcast_addr = ('255.255.255.255', self.discovery_port)
                    sock.sendto(message_json, broadcast_addr)
                except Exception as e:
                    logger.debug(f"广播失败: {e}")
                
                time.sleep(self.BROADCAST_INTERVAL)
        
        except Exception as e:
            logger.error(f"广播线程错误: {e}")
        finally:
            try:
                sock.close()
            except:
                pass
    
    def _listen_loop(self):
        """监听循环"""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.socket.bind(('', self.discovery_port))
            self.socket.settimeout(1.0)
            
            while self.running:
                try:
                    data, addr = self.socket.recvfrom(1024)
                    
                    # 忽略自己发送的广播
                    import socket as sock_module
                    host_ip = sock_module.gethostbyname(sock_module.gethostname())
                    if addr[0] == host_ip or addr[0] == '127.0.0.1':
                        continue
                    
                    try:
                        message = json.loads(data.decode('utf-8'))
                        device_info = DeviceInfo(
                            name=message.get("name", "Unknown"),
                            ip=addr[0],
                            port=message.get("port", 8888),
                            os_type=message.get("os_type", "Unknown"),
                            last_seen=time.time()
                        )
                        
                        self._update_device(device_info)
                    
                    except json.JSONDecodeError:
                        logger.debug(f"收到无效的发现消息: {data}")
                
                except socket.timeout:
                    # 检查设备超时
                    self._check_timeouts()
                    continue
                except Exception as e:
                    if self.running:
                        logger.error(f"监听线程错误: {e}")
        
        except Exception as e:
            logger.error(f"监听线程启动失败: {e}")
        finally:
            if self.socket:
                try:
                    self.socket.close()
                except:
                    pass
    
    def _update_device(self, device_info: DeviceInfo):
        """更新设备信息"""
        key = f"{device_info.ip}:{device_info.port}"
        
        with self.lock:
            is_new = key not in self.devices
            self.devices[key] = device_info
            
            if is_new and self.on_device_found:
                self.on_device_found(device_info)
    
    def _check_timeouts(self):
        """检查设备超时"""
        current_time = time.time()
        timeout_devices = []
        
        with self.lock:
            for key, device in list(self.devices.items()):
                if current_time - device.last_seen > self.DEVICE_TIMEOUT:
                    timeout_devices.append(device)
                    del self.devices[key]
        
        # 通知设备丢失
        if timeout_devices and self.on_device_lost:
            for device in timeout_devices:
                self.on_device_lost(device)
    
    def get_devices(self) -> List[DeviceInfo]:
        """获取所有发现的设备"""
        with self.lock:
            return list(self.devices.values())
    
    def refresh(self):
        """手动刷新设备列表"""
        self._check_timeouts()
