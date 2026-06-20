"""
Integration tests for US1 批次預設處理流程。

注意：整合測試需要 ffmpeg 環境。
若 ffmpeg 不可用，測試會被跳過。
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from sonicslicer.application.dto import BatchJobRequest, ProcessingSettingsDTO
from sonicslicer.domain.models import InputFileStatus


# ---------------------------------------------------------------------------
# Skip if ffmpeg not available
# ---------------------------------------------------------------------------

def _ffmpeg_available() -> bool:
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
        return True
    except (FileNotFoundError, subprocess.CalledProcessError):
        return False


requires_ffmpeg = pytest.mark.skipif(
    not _ffmpeg_available(),
    reason="ffmpeg 不可用，跳過整合測試",
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def sample_wav(tmp_path) -> Path:
    """產生 30 秒 sine wave .wav 測試樣本。"""
    out = tmp_path / "sample.wav"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", "sine=frequency=440:duration=30",
            "-ar", "16000", "-ac", "1",
            str(out),
        ],
        capture_output=True,
        check=True,
    )
    return out


@pytest.fixture
def sample_mp3(tmp_path) -> Path:
    """產生 30 秒 sine wave .mp3 測試樣本。"""
    out = tmp_path / "sample.mp3"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi",
            "-i", "sine=frequency=440:duration=30",
            "-ar", "16000", "-ac", "1",
            str(out),
        ],
        capture_output=True,
        check=True,
    )
    return out


def make_controller(audio_processor=None, slicer=None, output_writer=None):
    """建立 BatchController，依賴可以是 Mock 或真實實作。"""
    from PyQt6.QtWidgets import QApplication
    import sys

    app = QApplication.instance() or QApplication(sys.argv)

    from sonicslicer.workers.batch_pool import BatchPool
    from sonicslicer.application.batch_controller import BatchController

    pool = BatchPool()
    controller = BatchController(
        batch_pool=pool,
        audio_processor=audio_processor,
        slicer=slicer,
        output_writer=output_writer,
    )
    return controller, pool


# ---------------------------------------------------------------------------
# Tests: Multi-file Batch (with mocked processing)
# ---------------------------------------------------------------------------

class TestMultiFileBatch:
    @requires_ffmpeg
    def test_batch_with_two_wav_files_succeeds(self, tmp_path, sample_wav):
        """多個 .wav 批次，每個成功檔案都應產出對應片段。"""
        from sonicslicer.domain.audio_processor import AudioProcessor
        from sonicslicer.domain.slicer import Slicer
        from sonicslicer.infrastructure.ffmpeg_gateway import FFmpegGateway
        from sonicslicer.infrastructure.filesystem_gateway import FileSystemGateway
        from sonicslicer.infrastructure.output_writer import OutputWriter

        # 複製第二個測試檔
        sample_wav2 = tmp_path / "sample2.wav"
        shutil.copy(sample_wav, sample_wav2)

        ffmpeg_gw = FFmpegGateway()
        fs_gw = FileSystemGateway()
        processor = AudioProcessor(ffmpeg_gateway=ffmpeg_gw, fs_gateway=fs_gw)
        slicer = Slicer()
        writer = OutputWriter(ffmpeg_gateway=ffmpeg_gw, fs_gateway=fs_gw)

        controller, pool = make_controller(processor, slicer, writer)

        request = BatchJobRequest(
            files=[str(sample_wav), str(sample_wav2)],
            settings=ProcessingSettingsDTO(
                silence_threshold_seconds=2.0,
                segment_length_minutes=1.0,   # 1 分鐘切段，30 秒樣本會有 1 段
                overlap_seconds=5.0,
            ),
            max_concurrency=1,
        )

        job_id = controller.start(request)
        pool.wait_for_done()

        job = controller.get_job(job_id)
        assert job is not None

        success_files = [f for f in job.files if f.status == InputFileStatus.SUCCESS]
        assert len(success_files) == 2


class TestDefaultOutputDirectory:
    @requires_ffmpeg
    def test_outputs_to_source_directory_by_default(self, tmp_path, sample_wav):
        """預設輸出目錄應為來源檔所在目錄。"""
        from sonicslicer.domain.audio_processor import AudioProcessor
        from sonicslicer.domain.slicer import Slicer
        from sonicslicer.infrastructure.ffmpeg_gateway import FFmpegGateway
        from sonicslicer.infrastructure.filesystem_gateway import FileSystemGateway
        from sonicslicer.infrastructure.output_writer import OutputWriter

        ffmpeg_gw = FFmpegGateway()
        fs_gw = FileSystemGateway()
        processor = AudioProcessor(ffmpeg_gateway=ffmpeg_gw, fs_gateway=fs_gw)
        slicer = Slicer()
        writer = OutputWriter(ffmpeg_gateway=ffmpeg_gw, fs_gateway=fs_gw)

        controller, pool = make_controller(processor, slicer, writer)

        request = BatchJobRequest(
            files=[str(sample_wav)],
            settings=ProcessingSettingsDTO(
                silence_threshold_seconds=2.0,
                segment_length_minutes=1.0,
                overlap_seconds=5.0,
                output_directory_mode="source_directory",
            ),
            max_concurrency=1,
        )

        job_id = controller.start(request)
        pool.wait_for_done()

        job = controller.get_job(job_id)
        assert job is not None

        for f in job.files:
            if f.status == InputFileStatus.SUCCESS:
                for seg in f.segments:
                    assert seg.output_path.parent == sample_wav.parent


class TestProgressEvents:
    def test_progress_events_are_emitted(self, tmp_path):
        """批次執行過程中應發出進度事件。"""
        from unittest.mock import MagicMock, patch
        import sys
        from PyQt6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication(sys.argv)

        from sonicslicer.workers.batch_pool import BatchPool
        from sonicslicer.application.batch_controller import BatchController

        pool = BatchPool()
        progress_events = []
        pool.progress_updated.connect(lambda e: progress_events.append(e))

        # 使用 Mock 的依賴，確保測試不依賴 ffmpeg
        mock_processor = MagicMock()
        mock_slicer = MagicMock()
        mock_writer = MagicMock()

        from sonicslicer.domain.models import ProcessedAudioArtifact, OutputSegment
        mock_artifact = ProcessedAudioArtifact(
            source_file_id="f1",
            sample_rate=16000,
            channels=1,
            duration_seconds=60.0,
        )
        mock_seg = OutputSegment(
            source_file_id="f1",
            index=1,
            start_seconds=0.0,
            end_seconds=60.0,
        )
        mock_processor.process.return_value = mock_artifact
        mock_slicer.slice.return_value = [mock_seg]
        mock_writer.write.return_value = [tmp_path / "out.wav"]

        controller = BatchController(
            batch_pool=pool,
            audio_processor=mock_processor,
            slicer=mock_slicer,
            output_writer=mock_writer,
        )

        # 建立虛擬音訊檔
        wav_path = tmp_path / "fake.wav"
        wav_path.write_bytes(b"\x00" * 100)

        request = BatchJobRequest(
            files=[str(wav_path)],
            settings=ProcessingSettingsDTO(
                silence_threshold_seconds=2.0,
                segment_length_minutes=1.0,
                overlap_seconds=5.0,
            ),
            max_concurrency=1,
        )

        with patch(
            "sonicslicer.application.validators.validate_batch_job_request"
        ):
            job_id = controller.start(request)

        pool.wait_for_done()
        from PyQt6.QtWidgets import QApplication
        QApplication.processEvents()

        assert len(progress_events) > 0


# ---------------------------------------------------------------------------
# Tests: US3 - Error Control & Edge Cases (T028)
# ---------------------------------------------------------------------------

class TestBrokenFileHandling:
    def test_broken_file_triggers_error_event(self, tmp_path):
        """損毀音訊檔應觸發 file_error 事件（使用 Mock processor 模擬失敗）。"""
        import sys
        from PyQt6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication(sys.argv)

        from sonicslicer.workers.batch_pool import BatchPool
        from sonicslicer.application.batch_controller import BatchController

        pool = BatchPool()
        error_events = []
        pool.file_error.connect(lambda e: error_events.append(e))

        mock_processor = MagicMock()
        mock_processor.process.side_effect = RuntimeError("ffprobe 無法解析輸入檔案")
        mock_slicer = MagicMock()
        mock_writer = MagicMock()

        controller = BatchController(
            batch_pool=pool,
            audio_processor=mock_processor,
            slicer=mock_slicer,
            output_writer=mock_writer,
        )

        broken_file = tmp_path / "broken.wav"
        broken_file.write_bytes(b"not a wav")

        from unittest.mock import patch
        with patch("sonicslicer.application.validators.validate_batch_job_request"):
            from sonicslicer.application.dto import BatchJobRequest, ProcessingSettingsDTO
            request = BatchJobRequest(
                files=[str(broken_file)],
                settings=ProcessingSettingsDTO(
                    silence_threshold_seconds=2.0,
                    segment_length_minutes=1.0,
                    overlap_seconds=5.0,
                ),
                max_concurrency=1,
            )
            job_id = controller.start(request)

        pool.wait_for_done()

        assert len(error_events) == 1
        event = error_events[0]
        assert event.file_name == "broken.wav"
        assert event.recoverable is True
        assert "continue" in event.choices
        assert "stop" in event.choices

    def test_invalid_overlap_prevents_start(self, tmp_path):
        """overlap >= segment 時應被驗證器阻止，不進入處理流程。"""
        from unittest.mock import MagicMock
        from sonicslicer.application.batch_controller import BatchController
        from sonicslicer.application.validators import ValidationError
        from sonicslicer.application.dto import BatchJobRequest, ProcessingSettingsDTO

        pool = MagicMock()
        controller = BatchController(
            batch_pool=pool,
            audio_processor=MagicMock(),
            slicer=MagicMock(),
            output_writer=MagicMock(),
        )

        wav = tmp_path / "ok.wav"
        wav.write_bytes(b"\x00" * 10)

        request = BatchJobRequest(
            files=[str(wav)],
            settings=ProcessingSettingsDTO(
                silence_threshold_seconds=2.0,
                segment_length_minutes=1.0,   # 60 秒
                overlap_seconds=60.0,          # == 60 秒
            ),
            max_concurrency=1,
        )

        with pytest.raises(ValidationError) as exc_info:
            controller.start(request)
        assert "settings.overlap_seconds" in exc_info.value.errors
        # pool.start 不應被呼叫
        pool.start.assert_not_called()

    def test_empty_output_file_is_marked_correctly(self, tmp_path):
        """去噪後空輸出的檔案應標記為 empty_output。"""
        import sys
        from PyQt6.QtWidgets import QApplication

        app = QApplication.instance() or QApplication(sys.argv)

        from sonicslicer.workers.batch_pool import BatchPool
        from sonicslicer.application.batch_controller import BatchController
        from sonicslicer.domain.models import ProcessedAudioArtifact, InputFileStatus

        pool = BatchPool()
        completed_events = []
        pool.job_completed.connect(lambda e: completed_events.append(e))

        mock_processor = MagicMock()
        empty_artifact = ProcessedAudioArtifact(
            source_file_id="f1",
            sample_rate=16000,
            channels=1,
            duration_seconds=0.0,  # 空輸出
        )
        mock_processor.process.return_value = empty_artifact
        mock_slicer = MagicMock()
        mock_writer = MagicMock()

        controller = BatchController(
            batch_pool=pool,
            audio_processor=mock_processor,
            slicer=mock_slicer,
            output_writer=mock_writer,
        )

        wav = tmp_path / "empty.wav"
        wav.write_bytes(b"\x00" * 10)

        from unittest.mock import patch
        with patch("sonicslicer.application.validators.validate_batch_job_request"):
            from sonicslicer.application.dto import BatchJobRequest, ProcessingSettingsDTO
            request = BatchJobRequest(
                files=[str(wav)],
                settings=ProcessingSettingsDTO(
                    silence_threshold_seconds=2.0,
                    segment_length_minutes=1.0,
                    overlap_seconds=5.0,
                ),
                max_concurrency=1,
            )
            job_id = controller.start(request)

        pool.wait_for_done()

        job = controller.get_job(job_id)
        assert job is not None
        empty_files = [f for f in job.files if f.status == InputFileStatus.EMPTY_OUTPUT]
        assert len(empty_files) == 1
