from PyQt6.QtGui import QUndoStack, QUndoCommand
from PyQt6.QtWidgets import QGraphicsScene
from core import session_log


def _log(verb: str, items: list, scene=None):
    """Ghi vào session_log, kèm tên tab phiên làm việc."""
    if scene is None and items:
        scene = items[0].scene()
    name = getattr(scene, "session_name", "")
    tag = f"[{name}] " if name else ""
    for it in items:
        session_log.log(f"{tag}{verb}: {session_log.describe(it)}")


def _dep_points(scene, items: list) -> dict:
    """item → các PointItem đang có item trong _dependents (ghi lại trước khi gỡ)."""
    from items.point import PointItem
    pts = [p for p in scene.items() if isinstance(p, PointItem)]
    pts += [p for p in items if isinstance(p, PointItem) and p not in pts]
    return {it: [p for p in pts if it in p._dependents] for it in items}


def _detach(scene, items: list) -> dict:
    """Gỡ items khỏi scene; trả về liên kết phụ thuộc để gắn lại khi hoàn tác."""
    deps = _dep_points(scene, items)
    for item in items:
        scene.removeItem(item)
        if hasattr(item, 'remove_from_scene'):
            item.remove_from_scene()
    return deps


def _attach(scene, items: list, deps: dict):
    """Thêm lại items và khôi phục liên kết phụ thuộc (đường tròn, trung điểm…
    tiếp tục đi theo điểm của nó sau khi hoàn tác)."""
    for item in items:
        if item.scene() is not scene:     # tool có thể đã thêm sẵn (điểm mới)
            scene.addItem(item)
    for item in items:
        for p in deps.get(item, ()):
            p.add_dependent(item)
        if hasattr(item, 'update_position'):
            item.update_position()


class _AddCmd(QUndoCommand):
    def __init__(self, scene: QGraphicsScene, item):
        super().__init__("Add item")
        self.scene = scene
        self.item = item
        self.deps: dict = {}
        self._done = False

    def redo(self):
        _attach(self.scene, [self.item], self.deps)
        _log("Làm lại thêm" if self._done else "Thêm", [self.item],
             self.scene)
        self._done = True

    def undo(self):
        _log("Hoàn tác thêm", [self.item], self.scene)
        self.deps = _detach(self.scene, [self.item])


class _RemoveCmd(QUndoCommand):
    def __init__(self, scene: QGraphicsScene, items: list):
        super().__init__("Remove items")
        self.scene = scene
        self.items = list(items)
        self.deps: dict = {}
        self._done = False

    def redo(self):
        _log("Làm lại xóa" if self._done else "Xóa", self.items,
             self.scene)
        self._done = True
        self.deps = _detach(self.scene, self.items)

    def undo(self):
        _attach(self.scene, self.items, self.deps)
        _log("Hoàn tác xóa", self.items, self.scene)


class _VisibilityCmd(QUndoCommand):
    """Ẩn / hiện một nhóm item — undo khôi phục trạng thái cũ từng item."""

    def __init__(self, items: list, hidden: bool):
        super().__init__("Ẩn" if hidden else "Hiện")
        self.items      = list(items)
        self.new_hidden = hidden
        # Ghi lại trạng thái trước khi thực hiện
        self.old_states = [getattr(it, '_is_hidden', False) for it in items]

    def redo(self):
        _log("Ẩn" if self.new_hidden else "Hiện", self.items)
        for it in self.items:
            if hasattr(it, 'set_hidden'):
                it.set_hidden(self.new_hidden)

    def undo(self):
        _log("Hoàn tác ẩn/hiện", self.items)
        for it, old in zip(self.items, self.old_states):
            if hasattr(it, 'set_hidden'):
                it.set_hidden(old)


class _MoveCmd(QUndoCommand):
    def __init__(self, item, old_pos, new_pos):
        super().__init__("Move")
        self.item = item
        self.old_pos = old_pos
        self.new_pos = new_pos

    def redo(self):
        self.item.setPos(self.new_pos)
        _log("Di chuyển", [self.item])

    def undo(self):
        self.item.setPos(self.old_pos)
        _log("Hoàn tác di chuyển", [self.item])


class _LabelStyleCmd(QUndoCommand):
    """Đổi nội dung / font / cỡ chữ của nhãn."""
    def __init__(self, item, old_state, new_state):
        super().__init__("Label style")
        self.item = item
        self.old_state = old_state
        self.new_state = new_state

    def redo(self):
        self.item.apply_style_state(self.new_state)

    def undo(self):
        self.item.apply_style_state(self.old_state)


class _MoveGroupCmd(QUndoCommand):
    """Di chuyển nhiều item cùng lúc (tắt ràng buộc hình mẫu khi undo/redo)."""
    def __init__(self, moves: list):
        super().__init__("Move items")
        self.moves = list(moves)      # [(item, old_pos, new_pos)]

    def _apply(self, idx):
        from items.shape import constraints_suspended
        with constraints_suspended():
            for m in self.moves:
                m[0].setPos(m[idx])

    def redo(self):
        self._apply(2)
        _log("Di chuyển", [m[0] for m in self.moves])

    def undo(self):
        self._apply(1)
        _log("Hoàn tác di chuyển", [m[0] for m in self.moves])


class History:
    def __init__(self):
        self._stack = QUndoStack()

    @property
    def stack(self) -> QUndoStack:
        return self._stack

    def push_add(self, scene, item):
        self._stack.push(_AddCmd(scene, item))

    def push_add_batch(self, scene, items: list):
        self._stack.beginMacro("Add items")
        for item in items:
            self._stack.push(_AddCmd(scene, item))
        self._stack.endMacro()

    def push_remove(self, scene, items):
        if not isinstance(items, list):
            items = [items]
        self._stack.push(_RemoveCmd(scene, items))

    def push_visibility(self, items, hidden: bool):
        """Ẩn hoặc hiện danh sách items, với undo/redo."""
        if not isinstance(items, list):
            items = [items]
        self._stack.push(_VisibilityCmd(items, hidden))

    def push_move(self, item, old_pos, new_pos):
        self._stack.push(_MoveCmd(item, old_pos, new_pos))

    def push_move_group(self, moves: list):
        """moves = [(item, old_pos, new_pos)] — 1 bước undo cho cả nhóm."""
        moves = [m for m in moves if m[1] != m[2]]
        if len(moves) == 1:
            self.push_move(*moves[0])
        elif moves:
            self._stack.push(_MoveGroupCmd(moves))

    def push_label_style(self, item, old_state, new_state):
        if old_state != new_state:
            self._stack.push(_LabelStyleCmd(item, old_state, new_state))

    def can_undo(self) -> bool:
        return self._stack.canUndo()

    def can_redo(self) -> bool:
        return self._stack.canRedo()

    def undo(self):
        self._stack.undo()

    def redo(self):
        self._stack.redo()
