"""
SonicSlicer 對話框 - 驗證錯誤與 continue/stop 決策。
"""

from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class ValidationErrorDialog(QDialog):
    """顯示欄位驗證錯誤清單。"""

    def __init__(self, errors: dict[str, str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("設定錯誤")
        self.setMinimumWidth(400)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("以下設定有誤，請修正後再試："))

        for field, msg in errors.items():
            label = QLabel(f"• {msg}")
            label.setWordWrap(True)
            layout.addWidget(label)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


class FileErrorDialog(QDialog):
    """
    單檔錯誤對話框，讓使用者選擇 continue 或 stop。

    result_decision 屬性：執行後為 "continue" 或 "stop"。
    """

    def __init__(
        self,
        file_name: str,
        reason: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("檔案處理錯誤")
        self.setMinimumWidth(450)
        self.result_decision: str = "stop"

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(f"<b>{file_name}</b> 處理失敗："))

        reason_label = QLabel(reason)
        reason_label.setWordWrap(True)
        layout.addWidget(reason_label)

        layout.addWidget(QLabel("\n是否繼續處理其餘檔案？"))

        continue_btn = QPushButton("繼續其餘檔案")
        stop_btn = QPushButton("停止批次")

        continue_btn.clicked.connect(self._on_continue)
        stop_btn.clicked.connect(self._on_stop)

        layout.addWidget(continue_btn)
        layout.addWidget(stop_btn)

    def _on_continue(self) -> None:
        self.result_decision = "continue"
        self.accept()

    def _on_stop(self) -> None:
        self.result_decision = "stop"
        self.accept()
