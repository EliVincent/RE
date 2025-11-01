"""
Author: GG1214 qq127041897@gmail.com
Date: 2025-10-28 10:10:18
LastEditors: GG1214 qq127041897@gmail.com
LastEditTime: 2025-10-30 21:38:14
FilePath: \ACE-Re\main.py
Description: 这是默认设置,请设置`customMade`, 打开koroFileHeader查看配置 进行设置: https://github.com/OBKoro1/koro1FileHeader/wiki/%E9%85%8D%E7%BD%AE
"""

# -*- coding: utf-8 -*-

from watchdog.observers import Observer
from watchdog.events import *
import hashlib
import time
import os


def calculate_hash(file_path):
    """计算文件的 MD5 哈希值"""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):  # 分块读取文件
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


class SpecificFileEventHandler(FileSystemEventHandler):
    def on_any_event(self, event):
        pass

    # 直接输出
    def on_moved(self, event):
        pass

    # 记录，并且要保留创建的文件
    def on_created(self, event):
        pass

    # 记录
    def on_deleted(self, event):
        pass

    # 记录，要保留修改后的文件
    def on_modified(self, event):
        pass


class FileEventHandler(FileSystemEventHandler):
    def __init__(self, watch_dir):
        super().__init__()  # 调用父类的 __init__ 方法
        self.file_hashes = {}  # 子类的额外属性
        self.watch_dir = watch_dir
        self._initialize_hashes()
        self.start_time = time.time()

    def _initialize_hashes(self):
        """初始化监控目录下所有文件的哈希值"""
        for root, _, files in os.walk(self.watch_dir):
            for file in files:
                file_path = os.path.join(root, file)
                file_hash = calculate_hash(file_path)
                self.file_hashes[file_path] = file_hash
        print("初始化所有文件哈希值")

    def on_moved(self, event):
        print(
            f"移动: 从 {event.src_path} 到 {event.dest_path} at {time.time()-self.start_time:.6f}s"
        )
        self.file_hashes[event.dest_path] = self.file_hashes.pop(event.src_path, None)

    # 记录，并且要保留创建的文件
    def on_created(self, event):
        print(f"创建: {event.src_path} at {time.time()-self.start_time:.6f}s")
        self.file_hashes[event.src_path] = calculate_hash(event.src_path)

    # 记录
    def on_deleted(self, event):
        print(f"删除: {event.src_path} at {time.time()-self.start_time:.6f}s")

    # 记录，要保留修改后的文件
    def on_modified(self, event):
        new_hash = calculate_hash(event.src_path)
        old_hash = self.file_hashes.get(event.src_path)
        if new_hash != old_hash:
            self.file_hashes[event.src_path] = new_hash
            print(f"修改: {event.src_path} at {time.time()-self.start_time:.6f}s")


if __name__ == "__main__":

    watch_dir = "./TEST"
    observer = Observer()
    event_handler = FileEventHandler(watch_dir)
    observer.schedule(
        event_handler,
        watch_dir,
        recursive=True,
    )
    observer.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
