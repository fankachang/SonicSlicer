"""
Unit tests for validators.py 參數合法性驗證。

TDD：先撰寫測試，實作完成後應全數通過。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from sonicslicer.application.dto import BatchJobRequest, ProcessingSettingsDTO
from sonicslicer.application.validators import ValidationError, validate_batch_job_request


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def make_valid_request(tmp_path: Path) -> BatchJobRequest:
    """建立基本合法的 BatchJobRequest（含存在的 .wav 檔）。"""
    wav = tmp_path / "ok.wav"
    wav.write_bytes(b"\x00" * 10)
    return BatchJobRequest(
        files=[str(wav)],
        settings=ProcessingSettingsDTO(
            silence_threshold_seconds=2.0,
            segment_length_minutes=10.0,
            overlap_seconds=10.0,
            output_directory_mode="source_directory",
            output_directory=None,
            naming_pattern="{source_name}_part{index}",
        ),
        max_concurrency=1,
    )


# ---------------------------------------------------------------------------
# Tests: File List
# ---------------------------------------------------------------------------

class TestFileListValidation:
    def test_empty_file_list_raises(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.files = []
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "files" in exc_info.value.errors

    def test_unsupported_format_raises(self, tmp_path):
        mp4 = tmp_path / "video.mp4"
        mp4.write_bytes(b"\x00" * 10)
        request = make_valid_request(tmp_path)
        request.files = [str(mp4)]
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "files.format" in exc_info.value.errors

    def test_missing_file_raises(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.files = [str(tmp_path / "nonexistent.wav")]
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "files.missing" in exc_info.value.errors

    def test_valid_mp3_passes(self, tmp_path):
        mp3 = tmp_path / "audio.mp3"
        mp3.write_bytes(b"\x00" * 10)
        request = make_valid_request(tmp_path)
        request.files = [str(mp3)]
        validate_batch_job_request(request)  # 不應拋出

    def test_valid_wav_passes(self, tmp_path):
        validate_batch_job_request(make_valid_request(tmp_path))  # 不應拋出


# ---------------------------------------------------------------------------
# Tests: Silence Threshold
# ---------------------------------------------------------------------------

class TestSilenceThresholdValidation:
    def test_zero_threshold_raises(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.settings.silence_threshold_seconds = 0
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "settings.silence_threshold_seconds" in exc_info.value.errors

    def test_negative_threshold_raises(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.settings.silence_threshold_seconds = -1.0
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "settings.silence_threshold_seconds" in exc_info.value.errors

    def test_non_numeric_threshold_raises(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.settings.silence_threshold_seconds = "abc"  # type: ignore
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "settings.silence_threshold_seconds" in exc_info.value.errors


# ---------------------------------------------------------------------------
# Tests: Overlap vs Segment Length
# ---------------------------------------------------------------------------

class TestOverlapValidation:
    def test_overlap_equal_to_segment_raises(self, tmp_path):
        """overlap_seconds >= segment_length_minutes * 60 應阻止啟動（spec US3 AC1）。"""
        request = make_valid_request(tmp_path)
        request.settings.segment_length_minutes = 1.0  # 60 秒
        request.settings.overlap_seconds = 60.0        # 等於切段長度
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "settings.overlap_seconds" in exc_info.value.errors

    def test_overlap_greater_than_segment_raises(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.settings.segment_length_minutes = 1.0  # 60 秒
        request.settings.overlap_seconds = 70.0        # 大於切段長度
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "settings.overlap_seconds" in exc_info.value.errors

    def test_overlap_less_than_segment_passes(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.settings.segment_length_minutes = 1.0
        request.settings.overlap_seconds = 30.0  # 小於 60 秒
        validate_batch_job_request(request)  # 不應拋出

    def test_negative_overlap_raises(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.settings.overlap_seconds = -1.0
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "settings.overlap_seconds" in exc_info.value.errors


# ---------------------------------------------------------------------------
# Tests: Output Path
# ---------------------------------------------------------------------------

class TestOutputPathValidation:
    def test_custom_dir_without_path_raises(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.settings.output_directory_mode = "custom_directory"
        request.settings.output_directory = None
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "settings.output_directory" in exc_info.value.errors

    def test_custom_dir_with_path_passes(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.settings.output_directory_mode = "custom_directory"
        request.settings.output_directory = str(tmp_path / "output")
        validate_batch_job_request(request)  # 不應拋出


# ---------------------------------------------------------------------------
# Tests: Concurrency
# ---------------------------------------------------------------------------

class TestConcurrencyValidation:
    def test_zero_concurrency_raises(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.max_concurrency = 0
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "max_concurrency" in exc_info.value.errors

    def test_positive_concurrency_passes(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.max_concurrency = 4
        validate_batch_job_request(request)


# ---------------------------------------------------------------------------
# Tests: Naming Pattern
# ---------------------------------------------------------------------------

class TestNamingPatternValidation:
    def test_missing_source_name_token_raises(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.settings.naming_pattern = "output_{index}"
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "settings.naming_pattern" in exc_info.value.errors

    def test_missing_index_token_raises(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.settings.naming_pattern = "{source_name}_output"
        with pytest.raises(ValidationError) as exc_info:
            validate_batch_job_request(request)
        assert "settings.naming_pattern" in exc_info.value.errors

    def test_valid_naming_pattern_passes(self, tmp_path):
        request = make_valid_request(tmp_path)
        request.settings.naming_pattern = "{source_name}_{index}"
        validate_batch_job_request(request)
