"""
Author: GG1214 qq127041897@gmail.com
Date: 2025-10-28 19:21:58
LastEditors: GG1214 qq127041897@gmail.com
LastEditTime: 2025-10-30 21:25:15
FilePath: \ACE-Re\RMFileWatcher\RMFileWatcher.py
Description: 这是默认设置,请设置`customMade`, 打开koroFileHeader查看配置 进行设置: https://github.com/OBKoro1/koro1FileHeader/wiki/%E9%85%8D%E7%BD%AE
"""

# -*- coding: utf-8 -*-
from watchdog.observers import Observer
from watchdog.events import *
import time
import copy
from pathlib import Path

# * 操作记录类
from Operation import OperationType, OperationRecord

# * 快照存储类
from SnapShotStorage import (
    SnapShotStorage,
    SnapShotDatabase,
    calculate_hash,
    calculate_hash_bytes,
    calculate_hash_mixed,
)

OperationRecords = []


class SpecificFileEventHandler(FileSystemEventHandler):
    """
    * 事件处理器
    """

    def __init__(self, watch_dir: Path):
        super().__init__()  # 调用父类的 __init__ 方法
        self.watch_dir = watch_dir
        self.start_time = time.time()

    def on_created(self, event):
        op = None
        is_directory = event.is_directory
        path = Path(event.src_path)
        # 先更新文件树
        snapshotstorage.add_file_tree(path, is_directory)
        op = OperationRecord(
            timestamp=time.time(),
            operation=OperationType.CREATE,
            is_directory=is_directory,
            forward_new_path=(
                snapshotstorage.get_storage_path(
                    calculate_hash(path)
                    + snapshotstorage.file_hash_index.get(str(path))
                )
                if not is_directory
                else None
            ),
            path=path,
        )
        OperationRecords.append(op)
        print(
            f"创建{"文件夹" if is_directory else "文件"}: {event.src_path} at {op.timestamp:.6f}s"
        )

        # print(snapshotstorage.file_tree)

    # 真实判断路径是否是目录（根据文件树判断）
    def is_real_directory(self, path, file_tree):
        parts = path.relative_to(self.watch_dir).parts
        current = file_tree
        for part in parts:
            if part in current:
                current = current[part]
            else:
                return False
        return isinstance(current, dict)

    def on_deleted(self, event):
        """
        ! 基于windows底层机制,watchdog的on_created时间无法区分文件和文件夹 \n
        ! 其event.is_directory统一为false \n
        ! 详情可见https://github.com/gorakhargosh/watchdog/issues/158
        """
        op = None
        file_path = Path(event.src_path)
        is_directory = self.is_real_directory(file_path, snapshotstorage.file_tree)

        old_hash = (
            snapshotstorage.file_hash_index.get(str(file_path))
            if not is_directory
            else None
        )

        op = OperationRecord(
            timestamp=time.time(),
            operation=OperationType.DELETE,
            is_directory=is_directory,
            reverse_old_path=(
                snapshotstorage.get_storage_path(
                    calculate_hash(event.src_path) + old_hash,
                )
                if not is_directory
                else None
            ),
            reverse_snapshot_tree=snapshotstorage.remove_file_tree(
                Path(event.src_path), is_directory
            ),
            path=file_path,
        )
        OperationRecords.append(op)
        print(
            f"删除{"文件夹" if is_directory else "文件"}: {event.src_path} at {op.timestamp:.6f}s"
        )

    def on_modified(self, event):
        if event.is_directory:
            print(f"目录修改事件:{event.src_path},直接转给等价事件处理")
            return
        file_path = event.src_path
        new_hash = calculate_hash_bytes(file_path)
        old_hash = snapshotstorage.file_hash_index.get(file_path)
        if new_hash != old_hash and old_hash is not None:
            snapshotstorage.file_hash_index[file_path] = new_hash
            snapshotstorage.save_snapshot(Path(file_path))
            op = OperationRecord(
                timestamp=time.time(),
                operation=OperationType.MODIFY,
                is_directory=False,
                reverse_old_path=snapshotstorage.get_storage_path(
                    calculate_hash(file_path) + old_hash
                ),
                forward_new_path=snapshotstorage.get_storage_path(
                    calculate_hash(file_path) + new_hash
                ),
                path=Path(file_path),
            )
            OperationRecords.append(op)
            print(f"修改文件: {event.src_path} at {op.timestamp:.6f}s")

    # 重命名文件或文件夹
    def on_moved(self, event):
        old_path = event.src_path
        new_path = event.dest_path
        op = None
        is_directory = event.is_directory
        op = OperationRecord(
            timestamp=time.time(),
            operation=OperationType.MOVE,
            is_directory=is_directory,
            reverse_old_path=Path(old_path),
            forward_new_path=Path(new_path),
        )
        OperationRecords.append(op)
        snapshotstorage.move_file_tree(Path(old_path), Path(new_path))
        print(
            f"重命名{'文件夹' if is_directory else '文件'}: {old_path} -> {new_path} at {op.timestamp:.6f}s"
        )


watch_dir = Path(
    r"D:\ST\steamapps\common\Delta Force\Game\DeltaForce\Binaries\Win64\AntiCheatExpert"
)
# watch_dir = Path("./TEST")
observer = Observer()
snapshotstorage = SnapShotStorage(watch_dir)

initial_file_tree = copy.deepcopy(snapshotstorage.file_tree)
initial_file_hash_index = copy.deepcopy(snapshotstorage.file_hash_index)

event_handler = SpecificFileEventHandler(watch_dir)
observer.schedule(
    event_handler,
    watch_dir,
    recursive=True,
)
start_time = time.time()
observer.start()
try:
    while True:
        time.sleep(2)
        print(f"监控中... 已记录 {len(OperationRecords)} 条操作")
        for record in OperationRecords:
            print(record)
except KeyboardInterrupt:
    observer.stop()
end_time = time.time()

final_file_tree = snapshotstorage.file_tree
final_file_hash_index = snapshotstorage.file_hash_index

snapshotdatabase = SnapShotDatabase("./test.db")
session_id = snapshotdatabase.save_anything(
    watch_dir,
    start_time,
    end_time,
    initial_file_tree,
    initial_file_hash_index,
    final_file_tree,
    final_file_hash_index,
    OperationRecords,
)
snapshotdatabase.close()

# 按回车顺序处理每条记录
# input(f"准备回退操作: {record}，按回车继续...")
# snapshotstorage.reverse(OperationRecords)

# input(f"准备重放操作: {record}，按回车继续...")
# snapshotstorage.forward(OperationRecords)

# input(f"准备回退操作: {record}，按回车继续...")
# snapshotstorage.reverse()
