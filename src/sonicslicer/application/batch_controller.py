"""
BatchController - 協調批次工作生命週期的應用服務。
"""

from __future__ import annotations

import uuid
from pathlib import Path

from sonicslicer.application.dto import (
    BatchJobRequest,
    FileErrorDecision,
    JobCompletedEvent,
    JobProgressEvent,
)
from sonicslicer.application.validators import ValidationError, validate_batch_job_request
from sonicslicer.domain.models import (
    BatchJob,
    BatchJobStatus,
    BatchResult,
    InputAudioFile,
    JobProgress,
    OutputDirectoryMode,
    ProcessingSettings,
)


class BatchController:
    """
    協調批次工作生命週期的應用服務。

    負責：
        - 驗證 BatchJobRequest
        - 建立 BatchJob 並初始化 BatchResult
        - 呼叫 BatchPool 排程任務
        - 接收並轉送 continue/stop 決策
    """

    def __init__(self, batch_pool, audio_processor, slicer, output_writer, ffmpeg_gateway=None) -> None:
        self._pool = batch_pool
        self._audio_processor = audio_processor
        self._slicer = slicer
        self._output_writer = output_writer
        self._ffmpeg_gateway = ffmpeg_gateway
        self._jobs: dict[str, BatchJob] = {}

    # ------------------------------------------------------------------
    # Public API (契約文件 section 2)
    # ------------------------------------------------------------------

    def start(self, job_request: BatchJobRequest) -> str:
        """
        啟動批次工作。

        Returns
        -------
        str
            新建 BatchJob 的 job_id。

        Raises
        ------
        ValidationError
            若 request 驗證失敗，包含 field → message 對應。
        """
        validate_batch_job_request(job_request)

        # 若 DTO 帶有 ffmpeg 路徑，立即更新 gateway
        if self._ffmpeg_gateway is not None:
            self._ffmpeg_gateway.update_paths(
                job_request.settings.ffmpeg_path,
                job_request.settings.ffprobe_path,
            )

        job = self._build_job(job_request)
        self._jobs[job.job_id] = job

        job.status = BatchJobStatus.QUEUED
        job.status = BatchJobStatus.RUNNING

        self._pool.start(job, self._make_task)
        return job.job_id

    def handle_file_error(self, job_id: str, file_id: str, decision: str) -> None:
        """
        接收使用者對單檔錯誤的 continue/stop 決策。

        Parameters
        ----------
        job_id   : str — 目標批次工作 ID
        file_id  : str — 失敗檔案 ID
        decision : str — "continue" 或 "stop"
        """
        if decision not in ("continue", "stop"):
            raise ValueError(f"decision 必須為 'continue' 或 'stop'，收到：{decision!r}")
        self._pool.resolve_error(decision)

    def get_job(self, job_id: str) -> BatchJob | None:
        return self._jobs.get(job_id)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _build_job(self, req: BatchJobRequest) -> BatchJob:
        s = req.settings
        settings = ProcessingSettings(
            silence_threshold_seconds=s.silence_threshold_seconds,
            segment_length_minutes=s.segment_length_minutes,
            overlap_seconds=s.overlap_seconds,
            noise_reduction_db=s.noise_reduction_db,
            output_directory_mode=(
                OutputDirectoryMode.CUSTOM_DIRECTORY
                if s.output_directory_mode == "custom_directory"
                else OutputDirectoryMode.SOURCE_DIRECTORY
            ),
            output_directory=(
                Path(s.output_directory) if s.output_directory else None
            ),
            naming_pattern=s.naming_pattern,
            overwrite_existing=s.overwrite_existing,
        )

        files = [
            InputAudioFile(
                file_id=str(uuid.uuid4()),
                source_path=Path(fp),
                display_name=Path(fp).name,
                extension=Path(fp).suffix.lower(),
            )
            for fp in req.files
        ]

        concurrency = min(max(req.max_concurrency, 1), 8)

        job = BatchJob(
            job_id=str(uuid.uuid4()),
            settings=settings,
            files=files,
            max_concurrency=concurrency,
            progress=JobProgress(total_files=len(files)),
            result=BatchResult(job_id=""),  # job_id 在後面補上
        )
        job.result.job_id = job.job_id  # type: ignore[union-attr]
        return job

    def _make_task(self, job: BatchJob, audio_file: InputAudioFile):
        from sonicslicer.workers.processing_task import ProcessingTask

        return ProcessingTask(
            job=job,
            audio_file=audio_file,
            audio_processor=self._audio_processor,
            slicer=self._slicer,
            output_writer=self._output_writer,
        )
