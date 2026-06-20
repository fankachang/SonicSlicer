"""
Contract tests for desktop-batch-processing-contract.md

驗證 BatchController.start() 的欄位驗證、命名格式限制、
自訂輸出目錄語意，以及 file_error payload 格式。

TDD：契約測試定義前置，實作完成後全數通過。
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from sonicslicer.application.dto import (
    BatchJobRequest,
    FileErrorEvent,
    ProcessingSettingsDTO,
)
from sonicslicer.application.validators import ValidationError


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_controller(tmp_path: Path, audio_processor=None, slicer=None, output_writer=None):
    """建立 BatchController（不依賴 PyQt6 實際 QApplication）。"""
    from unittest.mock import MagicMock
    pool = MagicMock()
    pool.start = MagicMock()

    from sonicslicer.application.batch_controller import BatchController
    return BatchController(
        batch_pool=pool,
        audio_processor=audio_processor or MagicMock(),
        slicer=slicer or MagicMock(),
        output_writer=output_writer or MagicMock(),
    )


def make_valid_request(tmp_path: Path) -> BatchJobRequest:
    wav = tmp_path / "ok.wav"
    wav.write_bytes(b"\x00" * 10)
    return BatchJobRequest(
        files=[str(wav)],
        settings=ProcessingSettingsDTO(
            silence_threshold_seconds=2.0,
            segment_length_minutes=10.0,
            overlap_seconds=10.0,
            naming_pattern="{source_name}_part{index}",
        ),
        max_concurrency=1,
    )


# ---------------------------------------------------------------------------
# Tests: BatchController.start() request validation
# ---------------------------------------------------------------------------

class TestStartValidation:
    def test_empty_files_raises_validation_error(self, tmp_path):
        controller = make_controller(tmp_path)
        request = make_valid_request(tmp_path)
        request.files = []
        with pytest.raises(ValidationError) as exc_info:
            controller.start(request)
        assert "files" in exc_info.value.errors

    def test_invalid_format_raises_validation_error(self, tmp_path):
        mp4 = tmp_path / "video.mp4"
        mp4.write_bytes(b"\x00" * 10)
        controller = make_controller(tmp_path)
        request = make_valid_request(tmp_path)
        request.files = [str(mp4)]
        with pytest.raises(ValidationError) as exc_info:
            controller.start(request)
        assert "files.format" in exc_info.value.errors

    def test_overlap_gte_segment_raises_validation_error(self, tmp_path):
        controller = make_controller(tmp_path)
        request = make_valid_request(tmp_path)
        request.settings.segment_length_minutes = 1.0
        request.settings.overlap_seconds = 60.0  # == 1min * 60
        with pytest.raises(ValidationError) as exc_info:
            controller.start(request)
        assert "settings.overlap_seconds" in exc_info.value.errors

    def test_valid_request_returns_job_id(self, tmp_path):
        controller = make_controller(tmp_path)
        request = make_valid_request(tmp_path)
        job_id = controller.start(request)
        assert isinstance(job_id, str)
        assert len(job_id) > 0


# ---------------------------------------------------------------------------
# Tests: Naming Pattern Contract
# ---------------------------------------------------------------------------

class TestNamingPatternContract:
    def test_pattern_without_source_name_raises(self, tmp_path):
        controller = make_controller(tmp_path)
        request = make_valid_request(tmp_path)
        request.settings.naming_pattern = "output_{index}"
        with pytest.raises(ValidationError) as exc_info:
            controller.start(request)
        assert "settings.naming_pattern" in exc_info.value.errors

    def test_pattern_without_index_raises(self, tmp_path):
        controller = make_controller(tmp_path)
        request = make_valid_request(tmp_path)
        request.settings.naming_pattern = "{source_name}_output"
        with pytest.raises(ValidationError) as exc_info:
            controller.start(request)
        assert "settings.naming_pattern" in exc_info.value.errors

    def test_valid_pattern_passes(self, tmp_path):
        controller = make_controller(tmp_path)
        request = make_valid_request(tmp_path)
        request.settings.naming_pattern = "{source_name}_{index}"
        job_id = controller.start(request)
        assert job_id


# ---------------------------------------------------------------------------
# Tests: Custom Output Directory
# ---------------------------------------------------------------------------

class TestCustomOutputDirectory:
    def test_custom_dir_mode_without_path_raises(self, tmp_path):
        controller = make_controller(tmp_path)
        request = make_valid_request(tmp_path)
        request.settings.output_directory_mode = "custom_directory"
        request.settings.output_directory = None
        with pytest.raises(ValidationError) as exc_info:
            controller.start(request)
        assert "settings.output_directory" in exc_info.value.errors

    def test_custom_dir_mode_with_path_passes(self, tmp_path):
        controller = make_controller(tmp_path)
        request = make_valid_request(tmp_path)
        request.settings.output_directory_mode = "custom_directory"
        request.settings.output_directory = str(tmp_path / "out")
        job_id = controller.start(request)
        assert job_id


# ---------------------------------------------------------------------------
# Tests: FileErrorEvent payload（契約 section 3.2）
# ---------------------------------------------------------------------------

class TestFileErrorEventPayload:
    def test_file_error_event_has_required_fields(self):
        event = FileErrorEvent(
            job_id="job-123",
            file_id="file-002",
            file_name="broken.wav",
            reason="ffprobe 無法解析輸入檔案",
            recoverable=True,
            choices=["continue", "stop"],
        )
        assert event.event == "file_error"
        assert event.file_name == "broken.wav"
        assert event.reason == "ffprobe 無法解析輸入檔案"
        assert event.recoverable is True
        assert "continue" in event.choices
        assert "stop" in event.choices

    def test_file_error_choices_are_valid(self):
        event = FileErrorEvent(choices=["continue", "stop"])
        for choice in event.choices:
            assert choice in ("continue", "stop")


# ---------------------------------------------------------------------------
# Tests: handle_file_error decision validation
# ---------------------------------------------------------------------------

class TestHandleFileError:
    def test_invalid_decision_raises_value_error(self, tmp_path):
        controller = make_controller(tmp_path)
        with pytest.raises(ValueError):
            controller.handle_file_error("job-123", "file-002", "invalid")

    def test_continue_decision_accepted(self, tmp_path):
        controller = make_controller(tmp_path)
        # 不應拋出
        controller.handle_file_error("job-123", "file-002", "continue")

    def test_stop_decision_accepted(self, tmp_path):
        controller = make_controller(tmp_path)
        # 不應拋出
        controller.handle_file_error("job-123", "file-002", "stop")
