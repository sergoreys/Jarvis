from pathlib import Path
from PySide6.QtWidgets import QLabel
from PySide6.QtCore import Qt

class DropZone(QLabel):
    def __init__(self, callback):
        super().__init__('Перетащите сюда файлы JSON / JSONL')
        self.callback=callback
        self.setAcceptDrops(True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(85)
        self.setObjectName('dropZone')
    def files(self,event):
        urls=event.mimeData().urls()
        paths=[u.toLocalFile() for u in urls if u.isLocalFile()]
        return paths if paths and len(paths)==len(urls) and all(Path(p).is_file() and Path(p).suffix.lower() in ('.json','.jsonl') for p in paths) else []
    def dragEnterEvent(self,event):
        if self.files(event):event.acceptProposedAction()
    def dropEvent(self,event):
        paths=self.files(event)
        if paths:
            event.acceptProposedAction(); self.callback(paths)
