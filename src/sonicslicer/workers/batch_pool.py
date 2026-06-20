"""
BatchPool - 以 QThreadPool 管理批次處理任務的 worker 排程器。
"""

from __future__ import annotations

from PyQt6.QtCore import QObject, QThreadPool, pyqtSignal

from sonicslicer.application.dto import (
    FileErrorEvent,
    JobCompletedEvent,
    JobProgressEvent,
)
from sonicslicer.domain.models import BatchJob, BatchJobStatus, InputFileStatus


class BatchPool(QObject):
    """
    封裝 QThreadPool 的批次任務排程器。

    訊號（供 UI 層訂閱）：
        progress_updated  — 整體進度更新
        file_error        — 單檔錯誤（等待決策）
        job_completed     — 批次完成
    """

    progress_updated = pyqtSignal(object)   # JobProgressEvent
    file_error = pyqtSignal(object)         # FileErrorEvent
    job_completed = pyqtSignal(object)      # JobCompletedEvent

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._pool = QThreadPool()          # 私有池，避免汙染全域 QThreadPool
        self._job: BatchJob | None = None
        self._pending_error_file_id: str | None = None
        self._aborted: bool = False

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self, job: BatchJob, task_factory) -> None:
        """
        依 job.max_concurrency 設定 QThreadPool，並為每個檔案建立任務。

        Parameters
        ----------
        job           : BatchJob       — 已驗證的批次工作
        task_factory  : callable       — 工廠函式 f(job, file) -> QRunnable
        """
        self._job = job
        self._aborted = False
        self._pool.setMaxThreadCount(job.max_concurrency)

        for audio_file in job.files:
            task = task_factory(job, audio_file)
            task.signals.progress.connect(self._on_task_progress)
            task.signals.error.connect(self._on_task_error)
            task.signals.finished.connect(self._on_task_finished)
            self._pool.start(task)

    def resolve_error(self, decision: str) -> None:
        """
        接收使用者的 continue/stop 決策並繼續批次。

        Parameters
        ----------
        decision : str — "continue" 或 "stop"
        """
        if self._job is None:
            return

        if decision == "stop":
            self._aborted = True
            self._pool.clear()
            self._job.status = BatchJobStatus.STOPPED
            self._mark_remaining_skipped()
            self._emit_completed(stopped_by_user=True)
        else:
            # continue：繼續執行剩餘任務
            self._pending_error_file_id = None
            if self._job.status == BatchJobStatus.AWAITING_DECISION:
                self._job.status = BatchJobStatus.RUNNING
            self._check_completion()

    def wait_for_done(self) -> None:
        """等待所有任務完成（測試用）。"""
        self._pool.waitForDone()

    # ------------------------------------------------------------------
    # Slots (internal)
    # ------------------------------------------------------------------

    def _on_task_progress(self, event: JobProgressEvent) -> None:
        self.progress_updated.emit(event)

    def _on_task_error(self, event: FileErrorEvent) -> None:
        if self._job is None:
            return
        self._job.status = BatchJobStatus.AWAITING_DECISION
        self._pending_error_file_id = event.file_id
        self.file_error.emit(event)

    def _on_task_finished(self, _file_id: str) -> None:
        self._check_completion()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _check_completion(self) -> None:
        if self._job is None:
            return
        if self._job.status == BatchJobStatus.AWAITING_DECISION:
            return
        all_done = all(
            f.status
            in (
                InputFileStatus.SUCCESS,
                InputFileStatus.FAILED,
                InputFileStatus.SKIPPED,
                InputFileStatus.EMPTY_OUTPUT,
            )
            for f in self._job.files
        )
        if all_done:
            self._job.status = BatchJobStatus.COMPLETED
            self._emit_completed()

    def _mark_remaining_skipped(self) -> None:
        if self._job is None:
            return
        for f in self._job.files:
            if f.status == InputFileStatus.PENDING:
                f.status = InputFileStatus.SKIPPED

    def _emit_completed(self, stopped_by_user: bool = False) -> None:
        if self._job is None:
            return
        result = self._job.result
        event = JobCompletedEvent(
            job_id=self._job.job_id,
            successful_files=result.successful_files if result else 0,
            failed_files=result.failed_files if result else 0,
            empty_output_files=result.empty_output_files if result else 0,
            stopped_by_user=stopped_by_user,
        )
        self.job_completed.emit(event)
