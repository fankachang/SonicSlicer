"""
SonicSlicer 應用層資料傳輸物件（DTO）

與 contracts/desktop-batch-processing-contract.md 定義一致。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ProcessingSettingsDTO:
    silence_threshold_seconds: float = 2.0
    segment_length_minutes: float = 10.0
    overlap_seconds: float = 10.0
    noise_reduction_db: float = 10.0
    output_directory_mode: str = "source_directory"
    output_directory: str | None = None
    naming_pattern: str = "{source_name}_part{index}"
    overwrite_existing: bool = True
    ffmpeg_path: str | None = None
    ffprobe_path: str | None = None


@dataclass
class BatchJobRequest:
    """
    UI Layer 傳遞給 BatchController.start() 的請求物件。

    對應契約文件 section 2.1 BatchJobRequest。
    """

    files: list[str] = field(default_factory=list)
    settings: ProcessingSettingsDTO = field(default_factory=ProcessingSettingsDTO)
    max_concurrency: int = 2


@dataclass
class FileErrorDecision:
    """
    UI Layer 呼叫 BatchController.handle_file_error() 時傳入的決策。

    decision 允許值：'continue' 或 'stop'
    """

    job_id: str
    file_id: str
    decision: str  # "continue" | "stop"


@dataclass
class JobProgressEvent:
    """
    Worker/Application Layer 發送給 UI 的進度事件。

    對應契約文件 section 3.1 Job Progress Event。
    """

    event: str = "job_progress"
    job_id: str = ""
    current_file: str = ""
    completed_files: int = 0
    total_files: int = 0
    active_workers: int = 0
    percent: float = 0.0
    stage: str = ""


@dataclass
class FileErrorEvent:
    """
    Worker/Application Layer 發送給 UI 的檔案錯誤事件。

    對應契約文件 section 3.2 File Error Event。
    """

    event: str = "file_error"
    job_id: str = ""
    file_id: str = ""
    file_name: str = ""
    reason: str = ""
    recoverable: bool = True
    choices: list[str] = field(default_factory=lambda: ["continue", "stop"])


@dataclass
class JobCompletedEvent:
    """
    Application Layer 發送給 UI 的批次完成事件。

    對應契約文件 section 3.3 Job Completed Event。
    """

    event: str = "job_completed"
    job_id: str = ""
    successful_files: int = 0
    failed_files: int = 0
    empty_output_files: int = 0
    stopped_by_user: bool = False
