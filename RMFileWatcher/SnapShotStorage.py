from pathlib import Path
import hashlib
import time
import copy
import shutil
import tarfile
import os
import sqlite3
import json
from typing import Optional, List, Dict
from Operation import OperationType, OperationRecord


def calculate_hash(file_path):
    file_path = str(file_path)
    """计算文件的 MD5 哈希值"""
    hash_md5 = hashlib.md5()
    hash_md5.update(file_path.encode("utf-8"))
    return hash_md5.hexdigest()


def calculate_hash_bytes(file_path):
    file_path = str(file_path)
    """计算文件的 MD5 哈希值"""
    hash_md5 = hashlib.md5()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):  # 每次读取 4KB
            hash_md5.update(chunk)
    return hash_md5.hexdigest()


# 存文件必须使用这种，否则无法保存同文件路径不同内容的文件(无法恢复)
def calculate_hash_mixed(file_path):
    file_path = str(file_path)
    return calculate_hash(file_path) + calculate_hash_bytes(file_path)


class SnapShotStorage:
    """快照存储类 \n
    快照存储逻辑:
    1. 核心存储storage目录: 根据文件名和内容的同时hash进行存储,确保能存储所有版本的文件快照 \n
    2. 文件树file_tree: 记录当前文件夹的文件结构
    3. 内容列表file_hash_index: 记录当前路径对应的内容hash,方便快速定位存储路径(由于设计的核心存储目录为路径hash+内容hash,所以将hash(file_path)和file_hash_index[file_path])拼接,即可得到快照存储路径
    """

    def __init__(self, watch_dir: Path, base_dir=Path("./storage")):
        self.watch_dir = watch_dir
        self.base_dir = base_dir
        self.clear_storage()
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.file_hash_index = {}
        self.file_tree = self.build_file_tree(watch_dir)
        self._initialize_snapshotstorage()
        self.print_file_tree(watch_dir.name)

    def save_snapshot(self, path: Path):
        if path.is_file():
            snapshot_id = calculate_hash_mixed(path)
            storage_path = self.get_storage_path(snapshot_id)
            storage_path.parent.mkdir(parents=True, exist_ok=True)
            with open(storage_path, "wb") as f:
                with open(path, "rb") as original_file:
                    f.write(original_file.read())
        else:
            for sub_path in path.iterdir():
                print(sub_path)
                self.save_snapshot(sub_path)

    def get_storage_path(self, snapshot_id: str) -> Path:
        return self.base_dir / snapshot_id[:2] / snapshot_id[2:4] / snapshot_id

    def _initialize_snapshotstorage(self):
        self.save_snapshot(self.watch_dir)
        print("初始化快照存储")

    def clear_storage(self):
        """清理存储目录"""
        for root, dirs, files in os.walk(self.base_dir, topdown=False):
            for name in files:
                os.remove(os.path.join(root, name))
            for name in dirs:
                os.rmdir(os.path.join(root, name))
        print("清理存储目录")

    def build_file_tree(self, dir: Path):
        """递归构建文件树: 文件节点存储的是mixed hash"""
        tree = {}
        for item in dir.iterdir():
            if item.is_dir():
                tree[item.name] = self.build_file_tree(item)
            else:
                tree[item.name] = None
                self.file_hash_index[str(item)] = calculate_hash_bytes(item)
        return tree

    def print_file_tree(self, root_name: str, use_unicode=True):
        """打印文件树结构"""

        def walk(node: dict, prefix=""):
            items = sorted(node.items(), key=lambda kv: kv[0].lower())
            total = len(items)
            for i, (name, val) in enumerate(items):
                last = i == total - 1
                if use_unicode:
                    joint = "└── " if last else "├── "
                    pad = "    " if last else "│   "
                else:
                    joint = "`-- " if last else "|-- "
                    pad = "    " if last else "|   "

                if isinstance(val, dict):
                    print(f"{prefix}{joint}{name}/")
                    walk(val, prefix + pad)
                else:
                    print(f"{prefix}{joint}{name}")

        if root_name:
            print(root_name)
        walk(self.file_tree)

    # 向文件树中添加文件或文件夹
    def add_file_tree(self, dir: Path, is_directory: bool):
        parts = dir.relative_to(self.watch_dir).parts
        current = self.file_tree
        for part in parts[:-1]:
            current = current.setdefault(part, {})
        if is_directory:
            current[parts[-1]] = {}
        else:  # 文件
            current[parts[-1]] = None
            self.file_hash_index[str(dir)] = calculate_hash_bytes(dir)

        self.save_snapshot(dir)

    # 删除文件
    def remove_file_tree(self, dir: Path, is_directory: bool):
        parts = dir.relative_to(self.watch_dir).parts
        current = self.file_tree
        for part in parts[:-1]:
            current = current.get(part, {})
        removed = copy.deepcopy(current)
        if is_directory:
            current.pop(parts[-1], None)
        else:
            current.pop(parts[-1], None)
            self.file_hash_index.pop(str(dir), None)
        return removed

    # ! 文件移动(实测只有改名会触发移动事件，跨目录移动会触发删除和创建事件)
    # ! 注意移动文件夹也会触发(并且其内部文件居然触发的也是重命名事件)
    def move_file_tree(self, src: Path, dest: Path):
        if dest.is_file():
            self.file_hash_index[str(dest)] = self.file_hash_index.pop(str(src), None)
            self.save_snapshot(dest)
        parts_src = src.relative_to(self.watch_dir).parts
        parts_dest = dest.relative_to(self.watch_dir).parts
        current_src = self.file_tree
        for part in parts_src[:-1]:
            if part not in current_src:
                return
            current_src = current_src.get(part, {})
        item = current_src.pop(parts_src[-1], None)

        current_dest = self.file_tree
        for part in parts_dest[:-1]:
            current_dest = current_dest.setdefault(part, {})
        current_dest[parts_dest[-1]] = item

    # 重建文件系统(在path的基础上重建node表示的文件存储)
    def rebuild_file_system(self, path, node):
        print(path, node)
        for name, subtree in node.items():
            current_path = path / name
            if isinstance(subtree, dict):
                # 目录
                current_path.mkdir(exist_ok=True)
                self.rebuild_file_system(current_path, subtree)
            else:
                print(current_path)
                # 文件
                storage_path = self.get_storage_path(
                    calculate_hash(current_path)
                    + self.file_hash_index[str(current_path)]
                )
                shutil.copy2(storage_path, current_path)

    # 回退
    def reverse(self, OperationRecords):
        for record in reversed(OperationRecords):
            time.sleep(0.04)  # 为了观察效果，暂停0.5秒
            match record.operation:
                case OperationType.CREATE:
                    path = Path(record.path)
                    if record.is_directory:
                        if not any(path.iterdir()):
                            path.rmdir()
                        else:
                            shutil.rmtree(str(path))
                    else:
                        path.unlink()
                    self.remove_file_tree(path, record.is_directory)

                    print(f"Reversed CREATE: {path}")
                case OperationType.DELETE:
                    path = Path(record.path)
                    if not record.is_directory:  # 直接添加即可
                        storage_path = record.reverse_old_path
                        shutil.copy2(storage_path, path)
                        self.add_file_tree(path, record.is_directory)
                    else:
                        old_tree = record.reverse_snapshot_tree
                        parts = path.relative_to(self.watch_dir).parts
                        current = self.file_tree
                        # 定位文件树位置并恢复文件树
                        for part in parts[:-1]:
                            current = current.get(part, {})
                        current[parts[-1]] = old_tree[parts[-1]]
                        # 此时文件树已恢复成功，开始恢复实际文件
                        path.mkdir()
                        self.rebuild_file_system(path, old_tree[parts[-1]])

                    print(f"Reversed DELETE: {path}")

                case OperationType.MODIFY:
                    storage_old_path = record.reverse_old_path
                    shutil.copy2(storage_old_path, record.path)

                    print(f"Reversed MODIFY: {record.path}")

                case OperationType.MOVE:
                    src = record.forward_new_path
                    dest = record.reverse_old_path
                    if not dest.parent.exists():
                        dest.parent.mkdir(parents=True, exist_ok=True)
                    if not dest.exists():
                        Path(src).rename(dest)
                    else:
                        shutil.rmtree(str(src))
                    self.move_file_tree(Path(src), Path(dest))
                    print(f"Reversed MOVE: {src} -> {dest}")

    # 重放: 重放的本质是，从头正向执行一遍操作记录
    # 所以此时要求监听文件夹必须处在初始状态
    # 即首先要记录初始状态到最终状态的操作记录，然后恢复初始文件夹，此时重放，就可以将文件内容复现到最终状态(并且还原所有操作)
    def forward(self, OperationRecords):
        for record in OperationRecords:
            time.sleep(0.04)
            path = record.path
            match record.operation:
                case OperationType.CREATE:
                    if record.is_directory:
                        record.path.mkdir(exist_ok=True)
                    else:
                        storage_path = record.forward_new_path
                        shutil.copy2(storage_path, path)
                    self.add_file_tree(path, record.is_directory)

                    print(f"Forwarded CREATE: {path}")
                case OperationType.DELETE:
                    if record.is_directory:
                        if not any(path.iterdir()):
                            path.rmdir()
                        else:
                            shutil.rmtree(str(path))
                    else:
                        path.unlink()
                    self.remove_file_tree(path, record.is_directory)

                    print(f"Forwarded DELETE: {path}")

                case OperationType.MODIFY:
                    storage_path = record.forward_new_path
                    shutil.copy2(storage_path, path)

                    print(f"Forwarded MODIFY: {path}")

                case OperationType.MOVE:
                    src = record.reverse_old_path
                    dest = record.forward_new_path
                    if dest.exists():
                        continue
                    Path(src).rename(dest)
                    self.move_file_tree(Path(src), Path(dest))
                    print(f"Forwarded MOVE: {src} -> {dest}")


class SnapShotDatabase:
    def __init__(self, db_path):
        self.db_path = db_path
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._initialize_tables()

    def _initialize_tables(self):
        cursor = self.conn.cursor()
        # * 会话表
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id INTEGER PRIMARY KEY AUTOINCREMENT,
                watch_dir TEXT NOT NULL,
                start_time TIMESTAMP NOT NULL,
                end_time TIMESTAMP,
                direction BOOLEAN NOT NULL DEFAULT 1,
                initial_file_tree TEXT,
                initial_file_hash_index TEXT,
                final_file_tree TEXT,
                final_file_hash_index TEXT,

                description TEXT
            )
        """
        )
        # * 操作记录表
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS operation_records (
                record_id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                timestamp TIMESTAMP NOT NULL,
                operation_type TEXT NOT NULL,
                is_directory BOOLEAN NOT NULL,

                reverse_snapshot_tree BLOB,
                reverse_old_path TEXT,
                forward_snapshot_tree BLOB,
                forward_new_path TEXT,

                path TEXT NOT NULL,
                
                FOREIGN KEY (session_id) REFERENCES sessions(session_id)
            )
        """
        )
        # * 文件快照表
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS storage_snapshots (
                snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id INTEGER NOT NULL,
                archive_path TEXT NOT NULL,
                archive_size INTEGER,
                description TEXT,
                
                FOREIGN KEY (session_id) REFERENCES sessions(session_id)
            )
        """
        )

    def create_session(
        self,
        watch_dir: Path,
        start_time: float,
        end_time: float,
        initial_file_tree: Dict,
        initial_hash_index: Dict,
        final_file_tree: Dict,
        final_file_hash_index: Dict,
        description: str = "",
    ) -> int:
        cursor = self.conn.cursor()
        cursor.execute(
            """
            INSERT INTO sessions (watch_dir, start_time, end_time, initial_file_tree, initial_file_hash_index, final_file_tree, final_file_hash_index, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                str(watch_dir),
                start_time,
                end_time,
                json.dumps(initial_file_tree),
                json.dumps(initial_hash_index),
                json.dumps(final_file_tree),
                json.dumps(final_file_hash_index),
                description,
            ),
        )
        self.conn.commit()
        return cursor.lastrowid

    def get_session(self, session_id: int) -> Optional[Dict]:
        cursor = self.conn.cursor()
        cursor.execute(
            """
            SELECT * FROM sessions WHERE session_id = ?
        """,
            (session_id,),
        )
        row = cursor.fetchone()
        if row:
            res = dict(row)
            res["initial_file_tree"] = json.loads(res["initial_file_tree"])
            res["initial_file_hash_index"] = json.loads(res["initial_file_hash_index"])
            res["final_file_tree"] = json.loads(res["final_file_tree"])
            res["final_file_hash_index"] = json.loads(res["final_file_hash_index"])
            return res
        return None

    def save_operation_record(
        self,
        session_id: int,
        operation_record: OperationType,
    ) -> int:
        cursor = self.conn.cursor()
        cursor.execute(
            """
            INSERT INTO operation_records (session_id, timestamp, operation_type, is_directory, reverse_snapshot_tree, reverse_old_path, forward_snapshot_tree, forward_new_path, path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            (
                session_id,
                operation_record.timestamp,
                operation_record.operation.name,
                operation_record.is_directory,
                (
                    json.dumps(operation_record.reverse_snapshot_tree)
                    if operation_record.reverse_snapshot_tree
                    else None
                ),
                str(operation_record.reverse_old_path),
                (
                    json.dumps(operation_record.forward_snapshot_tree)
                    if operation_record.forward_snapshot_tree
                    else None
                ),
                str(operation_record.forward_new_path),
                str(operation_record.path),
            ),
        )
        self.conn.commit()
        return cursor.lastrowid

    # 批量保存操作记录
    def save_operation_records(
        self,
        session_id: int,
        operation_records: List[OperationType],
    ):
        cursor = self.conn.cursor()
        records_data = []
        for record in operation_records:
            records_data.append(
                (
                    session_id,
                    record.timestamp,
                    record.operation.name,
                    record.is_directory,
                    (
                        json.dumps(record.reverse_snapshot_tree)
                        if record.reverse_snapshot_tree
                        else None
                    ),
                    str(record.reverse_old_path),
                    (
                        json.dumps(record.forward_snapshot_tree)
                        if record.forward_snapshot_tree
                        else None
                    ),
                    str(record.forward_new_path),
                    str(record.path),
                )
            )
        cursor.executemany(
            """
            INSERT INTO operation_records (session_id, timestamp, operation_type, is_directory, reverse_snapshot_tree, reverse_old_path, forward_snapshot_tree, forward_new_path, path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
            records_data,
        )

        self.conn.commit()
        return len(records_data)

    def get_operation_records(
        self,
        session_id: int,
    ) -> List[OperationRecord]:
        cursor = self.conn.cursor()
        cursor.execute(
            """
            SELECT * FROM operation_records WHERE session_id = ? ORDER BY record_id ASC
        """,
            (session_id,),
        )
        rows = cursor.fetchall()
        records = []
        for row in rows:
            record = OperationRecord(
                timestamp=row["timestamp"],
                operation=OperationType[row["operation_type"]],
                is_directory=bool(row["is_directory"]),
                reverse_snapshot_tree=(
                    json.loads(row["reverse_snapshot_tree"])
                    if row["reverse_snapshot_tree"]
                    else None
                ),
                reverse_old_path=Path(row["reverse_old_path"]),
                forward_snapshot_tree=(
                    json.loads(row["forward_snapshot_tree"])
                    if row["forward_snapshot_tree"]
                    else None
                ),
                forward_new_path=Path(row["forward_new_path"]),
                path=Path(row["path"]),
            )
            records.append(record)
        return records

    def save_storage_snapshots(
        self,
        session_id: int,
        storage_path=Path("./storage"),
        snapshot_path=Path("./snapshots"),
    ) -> int:
        cursor = self.conn.cursor()
        archive_path = snapshot_path / f"archive_{session_id}.tar.gz"

        archive_path.parent.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive_path, "w:gz") as tar:
            for item in storage_path.iterdir():
                tar.add(item, arcname=item.name)

        cursor.execute(
            """
            INSERT INTO storage_snapshots (session_id, archive_path, archive_size, description)
            VALUES (?, ?, ?, ?)
        """,
            (
                session_id,
                str(archive_path),
                archive_path.stat().st_size,
                f"Snapshot archive for session {session_id}",
            ),
        )
        self.conn.commit()
        return cursor.lastrowid

    def restore_storage_snapshots(
        self,
        session_id: int,
        restore_path=Path("./storage"),
    ):
        cursor = self.conn.cursor()
        cursor.execute(
            """
            SELECT archive_path FROM storage_snapshots WHERE session_id = ?
        """,
            (session_id,),
        )
        row = cursor.fetchone()
        if row:
            archive_path = Path(row["archive_path"])
            if restore_path.exists():
                shutil.rmtree(restore_path, ignore_errors=True)
                restore_path.mkdir(parents=True, exist_ok=True)
            with tarfile.open(archive_path, "r:gz") as tar:
                tar.extractall(path=restore_path)
            print(f"Restored storage snapshots to {restore_path}")
        else:
            print(f"No storage snapshots found for session {session_id}")

    def save_anything(
        self,
        watch_dir: Path,
        start_time: float,
        end_time: float,
        initial_file_tree: Dict,
        initial_file_hash_index: Dict,
        final_file_tree: Dict,
        final_file_hash_index: Dict,
        operation_records: List[OperationType],
        description: str = "",
    ) -> int:
        start_time_ = time.time()
        print("Saving session and operation records...")
        session_id = self.create_session(
            watch_dir,
            start_time,
            end_time,
            initial_file_tree,
            initial_file_hash_index,
            final_file_tree,
            final_file_hash_index,
            description,
        )
        self.save_operation_records(session_id, operation_records)
        self.save_storage_snapshots(session_id)
        end_time_ = time.time()
        print(f"Session saved in {end_time_ - start_time_:.6f}s")
        return session_id

    def restore_anything(self, session_id: int):
        session = self.get_session(session_id)
        operation_records = self.get_operation_records(session_id)
        self.restore_storage_snapshots(session_id)
        return session, operation_records

    def close(self):
        self.conn.close()
