from enum import Enum
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List


class OperationType(Enum):
    CREATE = 1
    DELETE = 2
    MODIFY = 3
    MOVE = 4


@dataclass
class OperationRecord:
    """
    操作记录底层逻辑:
    1. CREATE: 记录创建的文件/文件夹路径，以及创建后的快照树
    2. DELETE: 记录删除的文件/文件夹路径，以及删除前的
    3. MODIFY: 记录修改的文件路径，修改前后的快照路径
    4. MOVE: 记录移动的文件/文件夹的源路径和目标路径，以及对应的快照路径
    """

    timestamp: float
    operation: OperationType
    is_directory: bool
    # 反向操作数据(就是记录操作完成之前是什么)
    reverse_snapshot_tree: Optional[List] = None
    reverse_old_path: Optional[Path] = None
    # 前向操作数据(就是记录操作完成之后是什么)
    forward_snapshot_tree: Optional[List] = None
    forward_new_path: Optional[Path] = None
    # 记录操作的文件路径
    path: Optional[Path] = None

    def __str__(self):
        match self.operation:
            case OperationType.CREATE:
                return f"<CREATE {'DIR' if self.is_directory else 'FILE'} at {self.forward_new_path} ts={self.timestamp:.3f}>"
            case OperationType.DELETE:
                return f"<DELETE {'DIR' if self.is_directory else 'FILE'} at {self.path} ts={self.timestamp:.3f}>"
            case OperationType.MODIFY:
                return f"<MODIFY FILE at {self.path} ts={self.timestamp:.3f}>"
            case OperationType.MOVE:
                return f"<MOVE {'DIR' if self.is_directory else 'FILE'} from {self.reverse_old_path} to {self.forward_new_path} ts={self.timestamp:.3f}>"
