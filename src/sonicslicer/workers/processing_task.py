"""
ProcessingTask - 單檔音訊處理的 QRunnable 任務封裝。
"""

from __future__ import annotations

from PyQt6.QtCore import QObject, QRunnable, pyqtSignal

from sonicslicer.application.dto import FileErrorEvent, JobProgressEvent
from sonicslicer.domain.models import (
    BatchJob,
    BatchJobStatus,
    FileResult,
    InputAudioFile,
    InputFileStatus,
)


class ProcessingTaskSignals(QObject):
    """ProcessingTask 發出的訊號集合。"""

    progress = pyqtSignal(object)   # JobProgressEvent
    error = pyqtSignal(object)      # FileErrorEvent
    finished = pyqtSignal(str)      # file_id


class ProcessingTask(QRunnable):
    """
    單個音訊檔的可排程處理任務。

    生命週期：
        1. __init__ — 接收 job、audio_file 與所有服務依賴
        2. run()    — 在 worker thread 執行完整處理管線
        3. 透過 signals 回報進度、錯誤與完成
    """

    def __init__(
        self,
        job: BatchJob,
        audio_file: InputAudioFile,
        audio_processor,
        slicer,
        output_writer,
    ) -> None:
        super().__init__()
        self.signals = ProcessingTaskSignals()
        self._job = job
        self._file = audio_file
        self._audio_processor = audio_processor
        self._slicer = slicer
        self._output_writer = output_writer

    # ------------------------------------------------------------------
    # QRunnable entry point
    # ------------------------------------------------------------------

    def run(self) -> None:
        job = self._job
        audio_file = self._file

        # 若批次已被使用者中止，跳過此檔案
        if job.status == BatchJobStatus.STOPPED:
            audio_file.status = InputFileStatus.SKIPPED
            self.signals.finished.emit(audio_file.file_id)
            return

        try:
            self._emit_progress("probing")
            audio_file.status = InputFileStatus.PROCESSING

            # 1. 去噪 + 靜默剔除
            self._emit_progress("denoising")
            artifact = self._audio_processor.process(audio_file, job.settings)
            audio_file.processed_artifact = artifact

            if artifact.duration_seconds <= 0:
                audio_file.status = InputFileStatus.EMPTY_OUTPUT
                audio_file.failure_reason = "去噪與靜默剔除後音訊為空"
                self._record_result(audio_file, [])
                self.signals.finished.emit(audio_file.file_id)
                return

            # 2. 切段
            self._emit_progress("slicing")
            segments = self._slicer.slice(artifact, job.settings)

            # 3. 輸出
            self._emit_progress("writing")
            output_paths = self._output_writer.write(
                segments=segments,
                audio_file=audio_file,
                settings=job.settings,
                artifact=artifact,
            )

            audio_file.segments = segments
            audio_file.status = InputFileStatus.SUCCESS
            self._record_result(audio_file, output_paths)

        except Exception as exc:  # noqa: BLE001
            audio_file.status = InputFileStatus.FAILED
            audio_file.failure_reason = str(exc)
            self._record_result(audio_file, [])
            self._emit_error(str(exc))
            return

        self._emit_progress("done")
        self.signals.finished.emit(audio_file.file_id)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _emit_progress(self, stage: str) -> None:
        completed = sum(
            1
            for f in self._job.files
            if f.status in (InputFileStatus.SUCCESS, InputFileStatus.FAILED,
                            InputFileStatus.EMPTY_OUTPUT, InputFileStatus.SKIPPED)
        )
        total = len(self._job.files)
        event = JobProgressEvent(
            job_id=self._job.job_id,
            current_file=self._file.display_name,
            completed_files=completed,
            total_files=total,
            percent=(completed / total * 100) if total > 0 else 0.0,
            stage=stage,
        )
        self.signals.progress.emit(event)

    def _emit_error(self, reason: str) -> None:
        event = FileErrorEvent(
            job_id=self._job.job_id,
            file_id=self._file.file_id,
            file_name=self._file.display_name,
            reason=reason,
            recoverable=True,
            choices=["continue", "stop"],
        )
        self.signals.error.emit(event)

    def _record_result(
        self,
        audio_file: InputAudioFile,
        output_paths: list,
    ) -> None:
        if self._job.result is None:
            return
        result = self._job.result
        if audio_file.status == InputFileStatus.SUCCESS:
            result.successful_files += 1
        elif audio_file.status == InputFileStatus.FAILED:
            result.failed_files += 1
        elif audio_file.status == InputFileStatus.EMPTY_OUTPUT:
            result.empty_output_files += 1

        result.file_results.append(
            FileResult(
                file_id=audio_file.file_id,
                status=audio_file.status.value,
                message=audio_file.failure_reason or "成功",
                output_paths=output_paths,
            )
        )
