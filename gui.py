import queue
import time

import requests
import sv_ttk
from requests.exceptions import ProxyError

import baidu
import utils
import threading

from tkinter import ttk
import tkinter as tk
import tkinter.messagebox as messagebox
from tkinter.font import Font
from tkinter.ttk import *

import urllib3
from urllib3.exceptions import InsecureRequestWarning


# URL文件
R_FILE_URL = 'url.txt'
# cookie文件
R_COOKIE_FILE = 'cookie.txt'
# 关键词文件
R_KEYWORD_FILE = '关键词.txt'

# 配置文件路径
R_CONFIG_FILE = 'config.json'

# 日志最大数量
LOGGER_LIMIT_MAX = 100
# 日志最大显示数量
LOGGER_LIMIT_SHOW = 50

# 证书禁用警告
urllib3.disable_warnings(InsecureRequestWarning)

# 任务停止标识
TASK_STOPPING_FLAG = False
# 日志停止标识
LOGGER_STOPPING_FLAG = False


# GUI窗口界面
class Application(tk.Frame):

    label_keyword: Label
    label_url: Label
    label_cookie: Label

    label_proxy: Label
    label_success: Label
    label_fail: Label

    button_stop: Button
    button_start: Button

    logger_treeview: Treeview

    def __init__(self, root=None, width=900, height=500):
        super().__init__(root)

        # 设置窗口标题
        root.title("BaiduSpider")
        # 计算居中窗口
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        left = (screen_width - width) / 2
        top = (screen_height - height) / 2
        # 设置窗口宽高并居中
        root.geometry("%dx%d+%d+%d" % (width, height, left, top))
        # 禁止拉伸缩放
        root.resizable(False, False)
        # 设置窗口图标
        root.iconbitmap(utils.get_file_path("assets/app.ico"))
        # 监听关闭事件
        root.protocol("WM_DELETE_WINDOW", self.on_closing)

        # 读取配置文件
        self.setting = utils.read_config(R_CONFIG_FILE)
        # 线程通知
        self.running = threading.Condition()

        # 设置参数
        self.setting_thread = tk.StringVar(value=self.setting.get("thread"))
        self.setting_delay = tk.StringVar(value=self.setting.get("delay"))
        self.setting_proxy = tk.StringVar(value=self.setting.get("proxy"))

        # 挂载窗口
        self.master = root
        self.pack(fill="both", expand=True)

        # 设置主题
        sv_ttk.set_theme("light")

        # 获取字体
        font = Font(family="Microsoft YaHei", size=9)
        # 全局样式
        style = ttk.Style()
        style.configure("TLabel", font=font)
        style.configure("TButton", font=font)
        style.configure("TEntry", font=font)
        style.configure("Treeview", font=font)

        # 全局frame
        self.frame = tk.Frame(self)
        self.frame.pack(fill="both", expand=True, padx=20, pady=20)

        # 创建组件
        self.create_setting_widgets()
        self.create_logger_widgets()
        self.create_status_widgets()

        # 日志队列
        self.logger_queue = queue.Queue(1000)
        # 任务队列
        self.task_queue: queue.Queue | None = None

        # 成功数量
        self.total_success = 0
        # 失败数量
        self.total_fail = 0

        # 启动文件统计线程
        StatisticalThread(self).start()
        # 启动日志线程
        LoggerThread(self, self.logger_queue).start()

    # 创建参数设置组件
    def create_setting_widgets(self):

        # 组件容器
        container = ttk.LabelFrame(self.frame, text="参数设置", padding=(10, 10))
        container.pack(side=tk.TOP, fill="both")

        # 上部分组件
        top = tk.Frame(container)
        top.columnconfigure(2, weight=1)
        top.pack(side=tk.TOP, fill="both", expand=True)


        # 线程数量输入框
        thread_input = tk.Frame(top)
        thread_input.grid(row=0, column=0, padx=10)

        Label(thread_input, text="线程数量", width=8).pack(side=tk.LEFT, padx=(0, 10))
        Entry(thread_input, textvariable=self.setting_thread, width=10).pack(side=tk.LEFT)

        # 提交延时输入框
        delay_input = tk.Frame(top)
        delay_input.grid(row=0, column=1, padx=10)

        Label(delay_input, text="提交延时", width=8).pack(side=tk.LEFT, padx=(0, 10))
        Entry(delay_input, textvariable=self.setting_delay, width=10).pack(side=tk.LEFT)

        # 操作按钮
        actions = tk.Frame(top)
        actions.grid(row=0, column=2, padx=10, sticky=tk.NSEW)

        self.button_stop = Button(actions, text="停止运行", width=10, command=self.on_stopping, takefocus=False)
        self.button_stop.pack(side=tk.RIGHT)
        self.button_stop.config(state=tk.DISABLED)

        self.button_start = Button(actions, text="开始运行", style="Accent.TButton", width=10, command=self.on_starting, takefocus=False)
        self.button_start.pack(side=tk.RIGHT, padx=(0, 10))

        # 下部分组件
        bottom = tk.Frame(container)
        bottom.columnconfigure(0, weight=1)
        bottom.pack(side=tk.BOTTOM, fill="both", expand=True)

        proxy_input = tk.Frame(bottom)
        proxy_input.pack(side=tk.BOTTOM, fill="both", expand=True, padx=10, pady=10)

        Label(proxy_input, text="代理API", width=8).pack(side=tk.LEFT, padx=(0, 10))
        Entry(proxy_input, textvariable=self.setting_proxy).pack(side=tk.LEFT, fill="both", expand=True)

        return

    # 创建运行日志组件
    def create_logger_widgets(self):
        # 组件容器
        container = Frame(self.frame, padding=(0,20,0,20))
        container.pack(side=tk.TOP, fill="both", expand=True)

        self.logger_treeview = Treeview(
            container,
            selectmode="browse",
            show="tree",
        )

        self.logger_treeview.pack(expand=True, fill=tk.BOTH)
        self.logger_treeview.column("#0", anchor=tk.W, stretch=tk.YES)

    # 创建状态显示组件
    def create_status_widgets(self):
        # 组件容器
        container = tk.Frame(self.frame)
        container.pack(side=tk.BOTTOM, fill="both")

        left = tk.Frame(container)
        left.pack(side=tk.LEFT, fill="both", expand=True)
        for index in [0, 1, 2]:
            left.columnconfigure(index, weight=1)

        self.label_keyword = Label(left, text="关键词: -")
        self.label_keyword.grid(row=0, column=0, sticky=tk.W)

        self.label_url = Label(left, text="URL数量: -")
        self.label_url.grid(row=0, column=1, sticky=tk.W)

        self.label_cookie = Label(left, text="Cookie数量: -")
        self.label_cookie.grid(row=0, column=2, sticky=tk.W)

        right = tk.Frame(container)
        right.pack(side=tk.RIGHT, fill="both", expand=True)
        for index in [0, 1, 2]:
            right.columnconfigure(index, weight=1)

        self.label_proxy = Label(right, text="代理使用: -")
        self.label_proxy.grid(row=0, column=0, sticky=tk.W)

        self.label_success = Label(right, text="成功数量: -")
        self.label_success.grid(row=0, column=1, sticky=tk.W)

        self.label_fail = Label(right, text="失败数量: -")
        self.label_fail.grid(row=0, column=2,sticky=tk.W)

        # messagebox.showinfo("提示信息","提示信息框")

        return

    # 记录运行日志
    def logger(self, msg: str):
        self.logger_queue.put(msg)

    # 开始运行事件
    def on_starting(self):

        # 设置按钮状态
        self.button_start.config(state=tk.DISABLED)
        self.button_stop.config(state=tk.ACTIVE)
        self.logger(f"开始运行")

        # 获取线程数量
        worker = utils.safe_str_num(self.setting_thread.get(),1)
        self.logger(f"工作线程数量: {worker}")

        # 全局系统代理池
        proxy = utils.ProxyPool(api=self.setting_proxy.get(), callback=self.on_use_proxy)

        # 是否启用代理
        if proxy.is_enable():
            # 预先获取代理
            try:
                proxy.prefetch()
                self.logger("接口代理模式: [使用代理API]")
            except Exception as e:
                self.on_button_reset()
                self.logger(f"代理获取失败: {e}")
        else:
            self.logger("接口代理模式: [使用系统访问]")

        # 设置运行状态
        global TASK_STOPPING_FLAG
        TASK_STOPPING_FLAG = False

        # 创建任务队列
        self.task_queue = queue.Queue(10000)

        # 启动任务生产线程
        ProducerThread(self.task_queue).start()

        # 获取每次提交延时
        delay = utils.safe_str_num(self.setting_delay.get(),0)

        # 创建并启动任务线程
        for i in range(worker):
            TaskWorkerThread(i + 1, proxy, self.task_queue, self, delay).start()

    # 重置按钮
    def on_button_reset(self):
        def button_reset(e):
            # 设置按钮状态
            self.button_start.config(state=tk.ACTIVE)
            self.button_stop.config(state=tk.DISABLED)

        self.master.after_idle(button_reset, None)

    # 更新统计
    def update_total(self, success: int = 0, fail: int = 0):
        def update_label(e):
            self.label_success.config(text=f"成功数量: {self.total_success}")
            self.label_fail.config(text=f"失败数量: {self.total_fail}")

        self.total_success += success
        self.total_fail += fail
        self.master.after_idle(update_label, None)
        pass

    # 程序停止运行事件
    def on_stopping(self):
        global TASK_STOPPING_FLAG

        if TASK_STOPPING_FLAG is True:
            return

        # 通知其他线程停止
        TASK_STOPPING_FLAG = True
        # 任务队列停止
        if self.task_queue is not None:
            self.task_queue.shutdown(immediate=True)
        # 恢复按钮状态
        self.on_button_reset()

    # 监听代理使用情况
    def on_use_proxy(self, counter):
        def update_label(count):
            self.label_proxy.config(text=f"代理使用: {count}")
        self.master.after_idle(update_label, counter)

    # 应用关闭事件
    def on_closing(self):
        global TASK_STOPPING_FLAG, LOGGER_STOPPING_FLAG

        if messagebox.askokcancel("退出", "确定退出吗？"):
            # 通知线程停止
            TASK_STOPPING_FLAG = True
            # 通知日志线程停止
            LOGGER_STOPPING_FLAG = True
            self.logger_queue.shutdown(immediate=True)
            # 写出配置文件
            self.setting["thread"] = self.setting_thread.get()
            self.setting["delay"] = self.setting_delay.get()
            self.setting["proxy"] = self.setting_proxy.get()
            utils.write_config(R_CONFIG_FILE, self.setting)

            # 销毁窗口
            self.master.destroy()
        return


# 数据统计线程
class StatisticalThread(threading.Thread):

    def __init__(self, gui: Application):
        threading.Thread.__init__(self)
        self.gui = gui
        self.root = gui.master

    def update_label(self, keyword, url, cookie):
        self.gui.label_keyword.config(text=f"关键词: {keyword}")
        self.gui.label_url.config(text=f"URL数量: {url}")
        self.gui.label_cookie.config(text=f"Cookie数量: {cookie}")
        self.root.update()
        return

    def run(self):
        # 统计关键词数量
        keyword_count = utils.file_count(R_KEYWORD_FILE)
        # 统计URL数量
        url_count = utils.file_count(R_FILE_URL)
        # 统计cookie数量
        cookie_count = utils.file_count(R_COOKIE_FILE)

        self.root.after_idle(self.update_label, keyword_count, url_count, cookie_count)
        return

# 日志线程
class LoggerThread(threading.Thread):

    def __init__(self, gui: Application, logger_queue: queue.Queue):
        threading.Thread.__init__(self)
        self.gui = gui
        self.queue = logger_queue

    def write_logger(self, msg: str):

        def _logger(message: str):
            rows = self.gui.logger_treeview.get_children()
            current_time = time.strftime('%m-%d %H:%M:%S', time.localtime())

            # 达到最大记录限制
            if len(rows) >= LOGGER_LIMIT_MAX:

                # 备份旧数据
                tmp = []
                for i in rows[LOGGER_LIMIT_SHOW:]:
                    value = self.gui.logger_treeview.item(i)
                    if value is not None:
                        tmp.append(value.get('text'))

                self.gui.logger_treeview.delete(*rows)

                for item in tmp:
                    self.gui.logger_treeview.insert(parent="", index="end", iid=None, text=item)

            self.gui.logger_treeview.insert(
                parent="",
                index="end",
                iid=None,
                text=f'[INFO] {current_time} - {message}'
            )

            last = self.gui.logger_treeview.get_children()[-1]
            # 滚动到最后一项
            self.gui.logger_treeview.see(last)

        self.gui.after_idle(_logger, msg)

    def run(self):
        while True:
            if LOGGER_STOPPING_FLAG:
                break

            try:
                msg = self.queue.get()
                self.write_logger(msg)
            except queue.ShutDown:
                pass
            except queue.Empty:
                pass

# 任务生产线程
class ProducerThread(threading.Thread):

    def __init__(self, task_queue: queue.Queue):
        threading.Thread.__init__(self)
        self.queue = task_queue

    def run(self):
        u = utils.get_yield_file(R_FILE_URL)
        k = utils.get_yield_file(R_KEYWORD_FILE)
        c = utils.get_yield_file(R_COOKIE_FILE)

        while True:
            if TASK_STOPPING_FLAG:
                break
            url = next(u)
            keyword = next(k)
            cookie = next(c)

            try:
                self.queue.put((url, keyword, cookie))
            except queue.ShutDown:
                break

# 任务工作线程
class TaskWorkerThread(threading.Thread):

    def __init__(self, tid: str | int, proxy: utils.ProxyPool, task_queue: queue.Queue, gui: Application, delay: int):
        threading.Thread.__init__(self)
        self.tid = tid
        self.proxy = proxy
        self.queue = task_queue
        self.gui = gui
        self.delay = delay

    def run(self):
        # 判断是否启用代理
        if self.proxy.is_enable():
            self.task_proxy()
        else:
            self.task_default()

    # 代理发送任务
    def task_proxy(self):

        # ----多次提交
        # 获取代理
        # proxy = self.proxy.get()
        # if proxy is None:
        #     self.gui.logger(f"[线程{self.tid}] 代理IP获取失败")
        #     return

        session = requests.Session()

        while True:
            if TASK_STOPPING_FLAG:
                break

            try:
                task = self.queue.get()

                # 参数提取
                url, keyword, cookie = task
                # URL解析处理
                url = baidu.parse(url)

                # ----单次提交
                # 获取代理
                proxy = self.proxy.get()
                if proxy is None:
                    self.gui.logger(f"[线程{self.tid}] 代理IP获取失败")
                    return

                # 发送请求
                try:
                    self.send_request(session, url, keyword, cookie, proxies=proxy)
                    self.gui.logger(f"[线程{self.tid}] <{proxy}> {url} 提交成功")
                    self.gui.update_total(1)
                except ProxyError as e:

                    # ----单次提交
                    self.gui.logger(f"[线程{self.tid}] <{proxy}> {url} 代理访问失败 -> {e}")
                    self.gui.update_total(0, 1)

                    # ----多次提交
                    # 切换代理IP
                    # proxy = self.proxy.get()
                    # if proxy is None:
                    #     self.gui.update_total(0, 1)
                    #     self.gui.logger(f"[线程{self.tid}] 代理IP获取失败")
                    #     return
                    # self.gui.logger(f"[线程{self.tid}] <{proxy}> 切换代理IP")
                    #
                    # try:
                    #     self.send_request(session, url, keyword, cookie, proxies=proxy)
                    #     self.gui.logger(f"[线程{self.tid}] <{proxy}> {url} 提交成功")
                    #     self.gui.update_total(1)
                    # except Exception as e:
                    #     self.gui.logger(f"[线程{self.tid}] <{proxy}> {url} 提交URL失败 -> {e}")
                    #     self.gui.update_total(0,1)

                except Exception as e:
                    self.gui.logger(f"[线程{self.tid}] <{proxy}> {url} 提交URL失败 -> {e}")
                    self.gui.update_total(0, 1)

                # 判断是否延时
                if self.delay > 0:
                    time.sleep(self.delay / 1000)

            except queue.ShutDown:
                pass
            except queue.Empty:
                pass

        pass

    # 默认发送任务
    def task_default(self):

        session = requests.Session()

        while True:
            if TASK_STOPPING_FLAG:
                break

            try:
                task = self.queue.get()

                # 参数提取
                url, keyword, cookie = task
                # URL解析处理
                url = baidu.parse(url)

                # 发送请求
                try:
                    self.send_request(session, url, keyword, cookie)
                    self.gui.logger(f"[线程{self.tid}] <无代理> {url} 提交成功")
                    self.gui.update_total(1)
                except Exception as e:
                    self.gui.logger(f"[线程{self.tid}] <无代理> {url} 提交URL失败 -> {e}")
                    self.gui.update_total(0, 1)

                # 判断是否延时
                if self.delay > 0:
                    time.sleep(self.delay / 1000)

            except queue.ShutDown:
                pass
            except queue.Empty:
                pass


    # 发送请求
    @staticmethod
    def send_request(session: requests.Session, url: str, kw: str, ck: str, proxies: str = None):

        # 处理查询参数
        query = baidu.get_query(url, kw)
        query_raw = '&'.join(f"{k}={v}" for k, v in query.items())

        # 处理cookie
        cookie = baidu.get_cookie(ck, query)
        cookie_raw = '; '.join(cookie)

        # 请求URL
        base_url = f"https://sclick.baidu.com/w.gif?{query_raw}"

        # 请求头
        headers = {
            'Host': 'sclick.baidu.com',
            'sec-ch-ua': '"Chromium";v="104", " Not A;Brand";v="99", "Google Chrome";v="104"',
            'sec-ch-ua-mobile': '?0',
            'sec-ch-ua-platform': '"Windows"',
            'Upgrade-Insecure-Requests': '1',
            'Accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8',
            'Sec-Fetch-Site': 'same-site',
            'Sec-Fetch-Mode': 'no-cors',
            'Sec-Fetch-User': '?1',
            'Sec-Fetch-Dest': 'image',
            'Accept-Encoding': 'gzip, deflate, br, zstd',
            'Accept-Language': 'zh-CN,zh;q=0.9',
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'Pragma': 'no-cache',
            'Referer': 'https://www.baidu.com/',
            'User-Agent': '',
            'Cookie': cookie_raw,
        }

        # 使用代理
        proxy = None
        if proxies is not None:
            proxy = {
                'http': proxies,
                'https': proxies,
            }

        # 发送请求
        resp = session.get(base_url, headers=headers, verify=False, proxies=proxy, timeout=2)
        if resp.status_code != 200:
            raise Exception(f"{resp.status_code}")

        return