#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基础功能测试脚本
用于验证程序的基础模块是否正常工作
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_imports():
    """测试模块导入"""
    print("测试模块导入...")
    try:
        from src.core.config_manager import ConfigManager
        from src.utils.logger import setup_logger
        from src.network.device_discovery import DeviceDiscovery
        from src.core.message_handler import MessageHandler
        print("✅ 所有模块导入成功")
        return True
    except Exception as e:
        print(f"❌ 模块导入失败: {e}")
        return False

def test_config():
    """测试配置管理"""
    print("\n测试配置管理...")
    try:
        from src.core.config_manager import ConfigManager
        config = ConfigManager()
        
        device_name = config.get_device_name()
        port = config.get_port()
        
        print(f"✅ 配置加载成功")
        print(f"   设备名称: {device_name}")
        print(f"   TCP端口: {port}")
        return True
    except Exception as e:
        print(f"❌ 配置测试失败: {e}")
        return False

def test_logger():
    """测试日志系统"""
    print("\n测试日志系统...")
    try:
        from src.utils.logger import setup_logger
        logger = setup_logger("Test")
        logger.info("这是一条测试日志")
        print("✅ 日志系统正常")
        return True
    except Exception as e:
        print(f"❌ 日志测试失败: {e}")
        return False

def test_message_handler():
    """测试消息处理"""
    print("\n测试消息处理...")
    try:
        from src.core.message_handler import MessageHandler, MessageType
        
        handler = MessageHandler()
        text_msg = MessageHandler.create_text_message("测试消息")
        
        assert text_msg["type"] == MessageType.TEXT.value
        assert "data" in text_msg
        
        print("✅ 消息处理正常")
        return True
    except Exception as e:
        print(f"❌ 消息处理测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("=" * 50)
    print("LocalTransfer 基础功能测试")
    print("=" * 50)
    
    results = []
    results.append(test_imports())
    results.append(test_config())
    results.append(test_logger())
    results.append(test_message_handler())
    
    print("\n" + "=" * 50)
    if all(results):
        print("✅ 所有测试通过！")
        return 0
    else:
        print("❌ 部分测试失败")
        return 1

if __name__ == "__main__":
    sys.exit(main())
