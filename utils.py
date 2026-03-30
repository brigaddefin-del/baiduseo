import os
import sys
import json
import threading
from typing import Callable

import requests


# IP代理池
class ProxyPool:

    def __init__(self, api: str, callback: Callable[[int], None] = None):
        # 接口地址
        self._api = api
        # 注册回调
        self._callback = callback
        # 线程锁
        self._mutex = threading.Lock()
        # 代理列表
        self._proxy = []
        # 已占用代理
        self._occupy = []
        # 使用统计
        self._counter = 0

    # 获取代理
    def get(self):
        with self._mutex:
            if len(self._proxy) == 0:
                # 获取新的代理列表
                result = self._get_proxy()
                # 获取不到代理列表
                if len(result) == 0:
                    return None
                # 追加到系统代理列表
                for item in result:
                    self._counter += 1
                    self._proxy.append(item)
                # 执行更新统计Hook
                self._exec_hook()

            # 获取一个代理
            proxy = self._proxy.pop()
            # 添加到占用列表
            self._occupy.append(proxy)

            return proxy

    # 预先获取代理
    def prefetch(self):
        # 获取新的代理列表
        result = self._get_proxy()
        # 获取不到代理列表
        if len(result) == 0:
            return None
        # 追加到系统代理列表
        for item in result:
            self._counter += 1
            self._proxy.append(item)
        # 执行更新统计Hook
        self._exec_hook()

    # 释放代理
    def discard(self, proxy):
        with self._mutex:
            if proxy in self._occupy:
                self._occupy.remove(proxy)

    # 是否启用代理
    def is_enable(self):
        return len(self._api.strip()) > 0

    # 请求代理接口
    def _get_proxy(self):
        response = requests.get(self._api)
        # 获取失败
        if response.status_code != 200:
            raise Exception(f"获取代理失败: [{response.status_code}] : {response.text}")

        # 解析代理数据
        proxy = []
        raws = response.text.splitlines()
        for line in raws:
            value = line.strip()
            if len(value) == 0:
                continue
            proxy.append(value)

        return proxy

    # 执行更新统计
    def _exec_hook(self):
        if self._callback is not None:
            self._callback(self._counter)


# 获取打包应用程序中数据文件的目录
def get_file_path(filename):
    if hasattr(sys, '_MEIPASS'):
        # 运行在打包模式下
        base_path = sys._MEIPASS
    else:
        # 运行在开发模式下
        base_path = os.path.abspath('.')

    return os.path.join(base_path, filename)

# 统计文件数据量
def file_count(file_path):
    try:
        with open(file_path, "r", encoding='utf8', errors='ignore') as f:
            return sum(1 for _ in f)
    except FileNotFoundError:
        return 0

# 读取配置信息
def read_config(config_path):
    config = {
        'thread': 1,
        'delay': 100,
        'proxy': '',
    }

    try:
        with open(config_path, 'r') as f:
            config.update(json.load(f))
    except FileNotFoundError:
        pass
    return config

# 写出配置信息
def write_config(config_path, config: dict[str, str]):
    with open(config_path, 'w') as f:
        f.write(json.dumps(config))

# 迭代器循环遍历读取文件
def get_yield_file(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        while True:
            for line in f:
                value = line.strip()
                if len(value) == 0:
                    continue
                yield value
            f.seek(0)

# 安全的字符串转数字
def safe_str_num(s: str, d: int):
    try:
        return int(s)
    except ValueError:
        return d
