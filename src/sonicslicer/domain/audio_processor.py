"""
AudioProcessor - 背景噪音抑制與靜默剔除的領域服務。

處理流程（採用 noisereduce + pydub，與舊版驗證方案一致）：
1. pydub.AudioSegment.from_file 載入（支援 mp3/wav，內部用 ffmpeg）
2. noisereduce.reduce_noise 去除背景噪音
3. pydub.silence.split_on_silence 剔除靜默（相對 dBFS 閾值）
4. 重新組合片段，寫出暫存 wav
5. 回傳 ProcessedAudioArtifact（含暫存路徑與時長）
"""

from __future__ import annotations

import uuid
import wave
from pathlib import Path

import noisereduce as nr
import numpy as np
from pydub import AudioSegment

# numba 在 macOS 上用 spawn 起子程序；強制設為 fork 或停用平行化
# 避免主程序被重新執行而產生多個視窗
import os as _os
_os.environ.setdefault("NUMBA_DISABLE_JIT", "0")
_os.environ.setdefault("NUMBA_NUM_THREADS", "1")

from sonicslicer.domain.models import (
    InputAudioFile,
    ProcessedAudioArtifact,
    ProcessingSettings,
    TimeRange,
)
from sonicslicer.infrastructure.ffmpeg_gateway import FFmpegGateway
from sonicslicer.infrastructure.filesystem_gateway import FileSystemGateway


class AudioProcessor:
    """
    使用 noisereduce + pydub 執行去噪與靜默剔除。

    與舊版驗證方案邏輯一致：
    - noisereduce.reduce_noise：頻譜減法去背景噪音
    - pydub.split_on_silence：相對 dBFS 閾值偵測靜默（自適應）
    """

    # 相對於 audio.dBFS 的靜默偵測偏移（dB）
    # 越負 → 偵測越嚴格（只剔除非常安靜的片段）
    # 越正 → 偵測越寬鬆（連比較大聲的段落也算靜默）
    _SILENCE_THRESH_OFFSET_DB: float = -14.0

    def __init__(
        self,
        ffmpeg_gateway: FFmpegGateway,
        fs_gateway: FileSystemGateway,
        sample_rate: int = 16000,
        channels: int = 1,
        enable_vad: bool = True,
        enable_highfreq_filter: bool = True,
    ) -> None:
        self._ffmpeg = ffmpeg_gateway
        self._fs = fs_gateway
        self._sample_rate = sample_rate
        self._channels = channels
        # enable_vad / enable_highfreq_filter 保留介面相容，目前由 noisereduce 統一處理
        self._enable_vad = enable_vad
        self._enable_highfreq_filter = enable_highfreq_filter

    def process(
        self,
        audio_file: InputAudioFile,
        settings: ProcessingSettings,
    ) -> ProcessedAudioArtifact:
        """
        對單一音訊檔執行去噪與靜默剔除。

        Returns
        -------
        ProcessedAudioArtifact
            包含處理後暫存 wav 路徑、時長與噪音 profile。
        """
        artifact_id = str(uuid.uuid4())
        work_dir = self._fs.create_work_dir(
            job_id=audio_file.file_id,
            file_id=artifact_id,
        )

        source = str(audio_file.source_path)

        # 0. 用 FFmpegGateway 先把來源轉為 WAV（使用正確的 ffmpeg 路徑）
        #    pydub 讀 WAV 不需要 ffprobe，從根本解決路徑問題。
        input_wav = work_dir / f"{artifact_id}_input.wav"
        self._ffmpeg.convert_to_wav(
            source_path=audio_file.source_path,
            output_path=input_wav,
        )

        # 1. pydub 載入 WAV（不需要 ffprobe）
        audio = AudioSegment.from_wav(str(input_wav))
        audio = audio.set_channels(1)  # 強制 mono
        sr = audio.frame_rate

        # 2. 轉為 float32 numpy 供 noisereduce 使用
        y = np.array(audio.get_array_of_samples(), dtype=np.float32)
        y /= (2 ** (audio.sample_width * 8 - 1))  # 正規化至 [-1, 1]

        # 3. noisereduce 頻譜減法去背景噪音
        y_denoised = nr.reduce_noise(y=y, sr=sr, stationary=True)

        # 4. 轉回 pydub AudioSegment（用於計算相對 dBFS 閾值）
        y_int16 = (y_denoised * 32767).clip(-32768, 32767).astype(np.int16)
        denoised_audio = AudioSegment(
            y_int16.tobytes(),
            frame_rate=sr,
            sample_width=2,
            channels=1,
        )

        # 5. 寫出去噪後的暫存 WAV
        denoised_wav = work_dir / f"{artifact_id}_denoised.wav"
        denoised_audio.export(str(denoised_wav), format="wav")

        # 6. ffmpeg silenceremove 快速剔除靜默（比 pydub 快 30-40 倍）
        silence_thresh_dbfs = denoised_audio.dBFS + self._SILENCE_THRESH_OFFSET_DB
        processed_wav = work_dir / f"{artifact_id}_processed.wav"
        self._ffmpeg.remove_silence(
            source_path=denoised_wav,
            output_path=processed_wav,
            silence_duration_seconds=settings.silence_threshold_seconds,
            silence_thresh_dbfs=silence_thresh_dbfs,
        )

        # 7. 計算處理後時長
        result_audio = AudioSegment.from_wav(str(processed_wav))
        duration = len(result_audio) / 1000.0

        # 7. 估算噪音 profile（供介面相容）
        noise_profile = self._estimate_noise_profile(y_denoised, sr)

        return ProcessedAudioArtifact(
            artifact_id=artifact_id,
            source_file_id=audio_file.file_id,
            sample_rate=sr,
            channels=1,
            duration_seconds=duration,
            pcm_path=processed_wav,   # 實際為 wav，由 OutputWriter 以 ffmpeg 轉檔
            noise_profile=noise_profile,
            removed_silence_ranges=[],
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _estimate_noise_profile(y: np.ndarray, sr: int) -> dict:
        """估算噪音 profile（以前 0.5 秒取樣）。"""
        noise_frames = int(0.5 * sr)
        seg = y[:noise_frames] if len(y) > noise_frames else y
        if len(seg) == 0:
            return {"rms": 0.0, "peak": 0.0}
        rms = float(np.sqrt(np.mean(seg.astype(np.float32) ** 2)))
        peak = float(np.max(np.abs(seg)))
        return {"rms": rms, "peak": peak}

