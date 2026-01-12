#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置管理器
"""

import json
import os
from pathlib import Path
from typing import Any, Dict
import platform

class ConfigManager:
    """配置管理器"""
    
    def __init__(self, config_path: str = None):
        """
        初始化配置管理器
        
        Args:
            config_path: 配置文件路径，默认为项目根目录下的config.json
        """
        if config_path is None:
            project_root = Path(__file__).parent.parent.parent
            config_path = project_root / "config.json"
        
        self.config_path = Path(config_path)
        self.config: Dict[str, Any] = {}
        self.load_config()
    
    def load_config(self):
        """加载配置文件"""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    self.config = json.load(f)
            except Exception as e:
                print(f"加载配置文件失败: {e}")
                self.config = self._get_default_config()
        else:
            self.config = self._get_default_config()
            self.save_config()
        
        # 初始化默认值
        self._init_defaults()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        # 获取默认保存路径
        if platform.system() == "Windows":
            default_path = os.path.join(os.path.expanduser("~"), "Downloads", "LocalTransfer")
        else:
            default_path = os.path.join(os.path.expanduser("~"), "Downloads", "LocalTransfer")
        
        # 获取设备名称
        device_name = platform.node() or "Unknown Device"
        
        return {
            "device": {
                "name": device_name,
                "port": 8888,
                "discovery_port": 8889
            },
            "network": {
                "timeout": 30,
                "max_connections": 10
            },
            "transfer": {
                "chunk_size": 8192,
                "max_threads": 4,
                "default_save_path": default_path,
                "enable_compression": False
            },
            "ui": {
                "theme": "light",
                "language": "zh_CN",
                "auto_start": False,
                "minimize_to_tray": True
            },
            "security": {
                "require_accept": True,
                "enable_encryption": False
            }
        }
    
    def _init_defaults(self):
        """初始化默认值"""
        defaults = self._get_default_config()
        for key, value in defaults.items():
            if key not in self.config:
                self.config[key] = value
            elif isinstance(value, dict):
                for sub_key, sub_value in value.items():
                    if sub_key not in self.config[key]:
                        self.config[key][sub_key] = sub_value
    
    def save_config(self):
        """保存配置文件"""
        try:
            # 确保目录存在
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(self.config_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"保存配置文件失败: {e}")
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值
        
        Args:
            key: 配置键，支持点号分隔的嵌套键，如 "device.name"
            default: 默认值
        
        Returns:
            配置值
        """
        keys = key.split('.')
        value = self.config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def set(self, key: str, value: Any):
        """
        设置配置值
        
        Args:
            key: 配置键，支持点号分隔的嵌套键
            value: 配置值
        """
        keys = key.split('.')
        config = self.config
        
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        config[keys[-1]] = value
        self.save_config()
    
    def get_device_name(self) -> str:
        """获取设备名称"""
        return self.get("device.name", platform.node() or "Unknown Device")
    
    def get_port(self) -> int:
        """获取TCP端口"""
        return self.get("device.port", 8888)
    
    def get_discovery_port(self) -> int:
        """获取UDP发现端口"""
        return self.get("device.discovery_port", 8889)
    
    def get_chunk_size(self) -> int:
        """获取传输块大小"""
        return self.get("transfer.chunk_size", 8192)
    
    def get_max_threads(self) -> int:
        """获取最大传输线程数"""
        return self.get("transfer.max_threads", 4)
    
    def get_default_save_path(self) -> str:
        """获取默认保存路径"""
        return self.get("transfer.default_save_path", "")
