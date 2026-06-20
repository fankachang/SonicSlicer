"""
Unit tests for AudioProcessor 去噪與靜默剔除邏輯。

TDD：先撰寫測試，實作完成後應全數通過。
"""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import numpy as np
import pytest

from sonicslicer.domain.models import (
    InputAudioFile,
    InputFileStatus,
    ProcessingSettings,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def settings():
    return ProcessingSettings(
        silence_threshold_seconds=2.0,
        segment_length_minutes=10.0,
        overlap_seconds=10.0,
    )


@pytest.fixture
def audio_file(tmp_path):
    p = tmp_path / "test.wav"
    p.write_bytes(b"\x00" * 100)
    return InputAudioFile(
        source_path=p,
        display_name="test.wav",
        extension=".wav",
        duration_seconds=30.0,
    )


@pytest.fixture
def mock_ffmpeg():
    gw = MagicMock()
    gw.probe.return_value = {
        "format": {"duration": "30.0"},
        "streams": [{"sample_rate": "16000", "channels": 1}],
    }
    gw.get_duration.return_value = 30.0
    return gw


@pytest.fixture
def mock_fs(tmp_path):
    gw = MagicMock()
    gw.create_work_dir.return_value = tmp_path / "work"
    (tmp_path / "work").mkdir()
    return gw


# ---------------------------------------------------------------------------
# Tests: Background Noise Suppression
# ---------------------------------------------------------------------------

class TestBackgroundNoiseSuppression:
    def test_process_returns_artifact(self, settings, audio_file, mock_ffmpeg, mock_fs, tmp_path):
        """process() 應回傳 ProcessedAudioArtifact，含有效 sample_rate 與 channels。"""
        from sonicslicer.domain.audio_processor import AudioProcessor

        # PCM 暫存：生成靜音 PCM（16-bit, mono, 16000Hz, 30 秒）
        pcm_path = tmp_path / "work" / "test.pcm"
        samples = np.zeros(16000 * 30, dtype=np.int16)
        pcm_path.write_bytes(samples.tobytes())

        mock_fs.create_work_dir.return_value = tmp_path / "work"
        mock_ffmpeg.export_pcm.return_value = pcm_path

        processor = AudioProcessor(ffmpeg_gateway=mock_ffmpeg, fs_gateway=mock_fs)
        artifact = processor.process(audio_file, settings)

        assert artifact.sample_rate > 0
        assert artifact.channels >= 1
        assert artifact.duration_seconds >= 0

    def test_noise_profile_is_populated(self, settings, audio_file, mock_ffmpeg, mock_fs, tmp_path):
        """process() 完成後 noise_profile 不應為空 dict。"""
        from sonicslicer.domain.audio_processor import AudioProcessor

        pcm_path = tmp_path / "work" / "test.pcm"
        # 產生含微量噪音的 PCM
        rng = np.random.default_rng(42)
        noise = (rng.normal(0, 100, 16000 * 30)).astype(np.int16)
        pcm_path.write_bytes(noise.tobytes())

        mock_fs.create_work_dir.return_value = tmp_path / "work"
        mock_ffmpeg.export_pcm.return_value = pcm_path

        processor = AudioProcessor(ffmpeg_gateway=mock_ffmpeg, fs_gateway=mock_fs)
        artifact = processor.process(audio_file, settings)

        assert isinstance(artifact.noise_profile, dict)
        assert len(artifact.noise_profile) > 0

    def test_process_with_pure_silence_returns_empty_duration(
        self, settings, audio_file, mock_ffmpeg, mock_fs, tmp_path
    ):
        """全靜音音訊去除靜默後 duration_seconds 應為 0。"""
        from sonicslicer.domain.audio_processor import AudioProcessor

        pcm_path = tmp_path / "work" / "test.pcm"
        # 30 秒全靜音
        samples = np.zeros(16000 * 30, dtype=np.int16)
        pcm_path.write_bytes(samples.tobytes())

        mock_fs.create_work_dir.return_value = tmp_path / "work"
        mock_ffmpeg.export_pcm.return_value = pcm_path

        # 設定靜默閾值為 0.5 秒，讓 30 秒全靜音被整個去除
        settings_strict = ProcessingSettings(
            silence_threshold_seconds=0.5,
            segment_length_minutes=10.0,
            overlap_seconds=10.0,
        )

        processor = AudioProcessor(ffmpeg_gateway=mock_ffmpeg, fs_gateway=mock_fs)
        artifact = processor.process(audio_file, settings_strict)

        assert artifact.duration_seconds == 0.0


# ---------------------------------------------------------------------------
# Tests: Silence Removal
# ---------------------------------------------------------------------------

class TestSilenceRemoval:
    def test_long_silence_is_removed(self, settings, audio_file, mock_ffmpeg, mock_fs, tmp_path):
        """超過閾值的靜默片段應被移除，removed_silence_ranges 應非空。"""
        from sonicslicer.domain.audio_processor import AudioProcessor

        pcm_path = tmp_path / "work" / "test.pcm"
        sample_rate = 16000
        duration = 20

        # 產生：10 秒有聲 + 5 秒靜音 + 5 秒有聲
        rng = np.random.default_rng(0)
        audio = rng.integers(-3000, 3000, sample_rate * 10, dtype=np.int16)
        silence = np.zeros(sample_rate * 5, dtype=np.int16)
        audio2 = rng.integers(-3000, 3000, sample_rate * 5, dtype=np.int16)
        samples = np.concatenate([audio, silence, audio2])
        pcm_path.write_bytes(samples.tobytes())

        mock_fs.create_work_dir.return_value = tmp_path / "work"
        mock_ffmpeg.export_pcm.return_value = pcm_path

        processor = AudioProcessor(ffmpeg_gateway=mock_ffmpeg, fs_gateway=mock_fs)
        artifact = processor.process(audio_file, settings)

        assert len(artifact.removed_silence_ranges) > 0

    def test_duration_reduced_after_silence_removal(
        self, settings, audio_file, mock_ffmpeg, mock_fs, tmp_path
    ):
        """靜默剔除後 duration 應小於原始長度。"""
        from sonicslicer.domain.audio_processor import AudioProcessor

        pcm_path = tmp_path / "work" / "test.pcm"
        sample_rate = 16000

        rng = np.random.default_rng(1)
        audio = rng.integers(-3000, 3000, sample_rate * 10, dtype=np.int16)
        silence = np.zeros(sample_rate * 10, dtype=np.int16)
        samples = np.concatenate([audio, silence])
        pcm_path.write_bytes(samples.tobytes())

        mock_fs.create_work_dir.return_value = tmp_path / "work"
        mock_ffmpeg.export_pcm.return_value = pcm_path

        processor = AudioProcessor(ffmpeg_gateway=mock_ffmpeg, fs_gateway=mock_fs)
        original_duration = len(samples) / sample_rate
        artifact = processor.process(audio_file, settings)

        assert artifact.duration_seconds < original_duration

    def test_short_silence_is_preserved(self, settings, audio_file, mock_ffmpeg, mock_fs, tmp_path):
        """低於靜默閾值的短靜默不應被移除。

        使用真實 SNR 分布：
        - 前 0.5s 為低振幅「背景噪音」（±200），noise_rms ≈ 115
        - 主音訊為高振幅訊號（±20000），遠高於 dB 閘控閾值
        - 0.5s 靜默低於 2 秒閾值，不應被移除
        """
        from sonicslicer.domain.audio_processor import AudioProcessor

        pcm_path = tmp_path / "work" / "test.pcm"
        sample_rate = 16000

        rng = np.random.default_rng(2)
        # 前 0.5 秒：低振幅，用於估計 noise profile
        noise_segment = rng.integers(-200, 200, int(sample_rate * 0.5), dtype=np.int16)
        # 主訊號：高振幅（SNR >> 30 dB），可通過 dB 閘控
        audio = rng.integers(-20000, 20000, sample_rate * 10, dtype=np.int16)
        # 0.5 秒靜音（閾值 2 秒，應被保留）
        short_silence = np.zeros(int(sample_rate * 0.5), dtype=np.int16)
        audio2 = rng.integers(-20000, 20000, sample_rate * 10, dtype=np.int16)
        samples = np.concatenate([noise_segment, audio, short_silence, audio2])
        pcm_path.write_bytes(samples.tobytes())

        mock_fs.create_work_dir.return_value = tmp_path / "work"
        mock_ffmpeg.export_pcm.return_value = pcm_path

        processor = AudioProcessor(ffmpeg_gateway=mock_ffmpeg, fs_gateway=mock_fs)
        artifact = processor.process(audio_file, settings)

        # 沒有靜默被移除（短靜默保留）
        assert len(artifact.removed_silence_ranges) == 0
