from SnapShotStorage import SnapShotStorage, SnapShotDatabase
from pathlib import Path

snapshotstorage = SnapShotStorage(Path("./TEST"))
snapshotdatabase = SnapShotDatabase("./test.db")
# 这里就负责根据session还原快照以及重放操作记录
session, OperationRecords = snapshotdatabase.restore_anything(1)
input("准备还原初始快照，按回车继续...")
snapshotstorage.file_tree, snapshotstorage.file_hash_index = (
    session["final_file_tree"],
    session["final_file_hash_index"],
)
snapshotstorage.reverse(OperationRecords)
input("准备重放操作记录，按回车继续...")
snapshotstorage.file_tree, snapshotstorage.file_hash_index = (
    session["final_file_tree"],
    session["final_file_hash_index"],
)
snapshotstorage.forward(OperationRecords)
