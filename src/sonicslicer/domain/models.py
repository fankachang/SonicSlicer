"""
SonicSlicer 核心領域資料模型

根據 data-model.md 定義。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class BatchJobStatus(str, Enum):
    DRAFT = "draft"
    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_DECISION = "awaiting_decision"
    COMPLETED = "completed"
    STOPPED = "stopped"
    FAILED = "failed"


class InputFileStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    EMPTY_OUTPUT = "empty_output"


class OutputDirectoryMode(str, Enum):
    SOURCE_DIRECTORY = "source_directory"
    CUSTOM_DIRECTORY = "custom_directory"


# ---------------------------------------------------------------------------
# Value Objects
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TimeRange:
    start_seconds: float
    end_seconds: float

    def __post_init__(self) -> None:
        if self.start_seconds < 0:
            raise ValueError("start_seconds 必須 >= 0")
        if self.end_seconds <= self.start_seconds:
            raise ValueError("end_seconds 必須 > start_seconds")

    @property
    def duration(self) -> float:
        return self.end_seconds - self.start_seconds


@dataclass
class JobProgress:
    total_files: int
    completed_files: int = 0
    current_file_id: str | None = None
    percent: float = 0.0
    active_workers: int = 0

    def update_percent(self) -> None:
        if self.total_files > 0:
            self.percent = (self.completed_files / self.total_files) * 100.0


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


@dataclass
class ProcessingSettings:
    silence_threshold_seconds: float = 2.0
    segment_length_minutes: float = 10.0
    overlap_seconds: float = 10.0
    noise_reduction_db: float = 10.0
    output_directory_mode: OutputDirectoryMode = OutputDirectoryMode.SOURCE_DIRECTORY
    output_directory: Path | None = None
    naming_pattern: str = "{source_name}_part{index}"
    overwrite_existing: bool = True

    def validate(self) -> list[str]:
        """回傳驗證錯誤清單，空清單表示合法。"""
        errors: list[str] = []
        if self.silence_threshold_seconds <= 0:
            errors.append("silence_threshold_seconds 必須 > 0")
        if self.segment_length_minutes <= 0:
            errors.append("segment_length_minutes 必須 > 0")
        if self.overlap_seconds < 0:
            errors.append("overlap_seconds 必須 >= 0")
        if self.overlap_seconds >= self.segment_length_minutes * 60:
            errors.append("overlap_seconds 必須 < segment_length_minutes * 60")
        if not (5.0 <= self.noise_reduction_db <= 30.0):
            errors.append("noise_reduction_db 必須在 5 至 30 dB 之間")
        if (
            self.output_directory_mode == OutputDirectoryMode.CUSTOM_DIRECTORY
            and self.output_directory is None
        ):
            errors.append("自訂輸出目錄模式下 output_directory 不可為空")
        return errors


# ---------------------------------------------------------------------------
# Audio Artifacts
# ---------------------------------------------------------------------------


@dataclass
class ProcessedAudioArtifact:
    artifact_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source_file_id: str = ""
    sample_rate: int = 0
    channels: int = 1
    duration_seconds: float = 0.0
    pcm_path: Path = field(default_factory=lambda: Path(""))
    noise_profile: dict = field(default_factory=dict)
    removed_silence_ranges: list[TimeRange] = field(default_factory=list)

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.duration_seconds < 0:
            errors.append("duration_seconds 必須 >= 0")
        if self.sample_rate <= 0:
            errors.append("sample_rate 必須 > 0")
        if self.channels < 1:
            errors.append("channels 必須 >= 1")
        return errors


@dataclass
class OutputSegment:
    segment_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source_file_id: str = ""
    index: int = 1
    start_seconds: float = 0.0
    end_seconds: float = 0.0
    overlap_from_previous_seconds: float = 0.0
    output_path: Path = field(default_factory=lambda: Path(""))
    format: str = "mp3"

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.index < 1:
            errors.append("index 必須 >= 1")
        if self.start_seconds < 0:
            errors.append("start_seconds 必須 >= 0")
        if self.end_seconds <= self.start_seconds:
            errors.append("end_seconds 必須 > start_seconds")
        if self.index == 1 and self.overlap_from_previous_seconds != 0:
            errors.append("第一段的 overlap_from_previous_seconds 必須為 0")
        return errors


# ---------------------------------------------------------------------------
# Input / Batch
# ---------------------------------------------------------------------------


@dataclass
class InputAudioFile:
    file_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    source_path: Path = field(default_factory=lambda: Path(""))
    display_name: str = ""
    extension: str = ""
    duration_seconds: float = 0.0
    status: InputFileStatus = InputFileStatus.PENDING
    failure_reason: str | None = None
    processed_artifact: ProcessedAudioArtifact | None = None
    segments: list[OutputSegment] = field(default_factory=list)

    def validate(self) -> list[str]:
        errors: list[str] = []
        if self.extension.lower() not in (".mp3", ".wav"):
            errors.append(f"不支援的副檔名：{self.extension}，必須為 .mp3 或 .wav")
        if not self.source_path.exists():
            errors.append(f"來源檔案不存在：{self.source_path}")
        return errors


@dataclass
class FileResult:
    file_id: str
    status: str  # success / failed / empty_output / skipped
    message: str
    output_paths: list[Path] = field(default_factory=list)


@dataclass
class BatchResult:
    job_id: str
    successful_files: int = 0
    failed_files: int = 0
    empty_output_files: int = 0
    stopped_by_user: bool = False
    file_results: list[FileResult] = field(default_factory=list)


@dataclass
class BatchJob:
    job_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = field(default_factory=datetime.now)
    settings: ProcessingSettings = field(default_factory=ProcessingSettings)
    files: list[InputAudioFile] = field(default_factory=list)
    status: BatchJobStatus = BatchJobStatus.DRAFT
    max_concurrency: int = 1
    progress: JobProgress = field(default_factory=lambda: JobProgress(total_files=0))
    result: BatchResult | None = None

    def validate(self) -> list[str]:
        errors: list[str] = []
        if not self.files:
            errors.append("至少需要 1 個輸入檔案")
        if self.max_concurrency < 1:
            errors.append("max_concurrency 必須 >= 1")
        errors.extend(self.settings.validate())
        return errors

    def can_transition_to(self, new_status: BatchJobStatus) -> bool:
        allowed: dict[BatchJobStatus, list[BatchJobStatus]] = {
            BatchJobStatus.DRAFT: [BatchJobStatus.QUEUED],
            BatchJobStatus.QUEUED: [BatchJobStatus.RUNNING],
            BatchJobStatus.RUNNING: [
                BatchJobStatus.AWAITING_DECISION,
                BatchJobStatus.COMPLETED,
                BatchJobStatus.FAILED,
                BatchJobStatus.STOPPED,
            ],
            BatchJobStatus.AWAITING_DECISION: [
                BatchJobStatus.RUNNING,
                BatchJobStatus.STOPPED,
            ],
            BatchJobStatus.COMPLETED: [],
            BatchJobStatus.STOPPED: [],
            BatchJobStatus.FAILED: [],
        }
        return new_status in allowed.get(self.status, [])
