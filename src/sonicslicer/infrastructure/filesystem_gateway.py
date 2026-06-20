"""
FileSystemGateway - 封裝檔案系統操作的基礎設施層。
"""

from __future__ import annotations

import shutil
import tempfile
import uuid
from pathlib import Path


class FileSystemGateway:
    """
    負責暫存目錄管理、輸出目錄建立與同名檔覆寫的 gateway。
    """

    # ------------------------------------------------------------------
    # Temporary Work Directory
    # ------------------------------------------------------------------

    def create_work_dir(self, job_id: str, file_id: str) -> Path:
        """
        為每個輸入檔建立獨立暫存工作目錄，避免併發任務互相覆蓋。

        回傳已建立的暫存目錄 Path。
        """
        work_dir = Path(tempfile.gettempdir()) / "sonicslicer" / job_id / file_id
        work_dir.mkdir(parents=True, exist_ok=True)
        return work_dir

    def cleanup_work_dir(self, work_dir: Path) -> None:
        """
        刪除暫存工作目錄（任務成功後呼叫）。

        目錄不存在時靜默忽略。
        """
        if work_dir.exists():
            shutil.rmtree(work_dir, ignore_errors=True)

    # ------------------------------------------------------------------
    # Output Directory
    # ------------------------------------------------------------------

    def resolve_output_dir(
        self,
        source_path: Path,
        output_directory_mode: str,
        output_directory: Path | None,
    ) -> Path:
        """
        依輸出目錄模式決定最終輸出目錄。

        - source_directory：與來源檔同目錄。
        - custom_directory：使用者指定目錄，不存在時自動建立。
        """
        if output_directory_mode == "custom_directory":
            if output_directory is None:
                raise ValueError("custom_directory 模式下 output_directory 不可為空")
            output_directory.mkdir(parents=True, exist_ok=True)
            return output_directory
        return source_path.parent

    def write_segment(
        self,
        source_path: Path,
        output_path: Path,
        overwrite: bool = True,
    ) -> Path:
        """
        將 source_path 複製到 output_path。

        若 overwrite=True，同名檔直接覆寫。
        若 overwrite=False 且目標已存在，拋出 FileExistsError。
        """
        if output_path.exists() and not overwrite:
            raise FileExistsError(f"輸出檔已存在：{output_path}")
        shutil.copy2(source_path, output_path)
        return output_path

    def exists(self, path: Path) -> bool:
        return path.exists()

    def is_readable(self, path: Path) -> bool:
        try:
            with open(path, "rb"):
                return True
        except OSError:
            return False
