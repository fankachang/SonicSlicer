"""
FFmpegGateway - 封裝所有 ffprobe/ffmpeg 操作的基礎設施層。
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path


class FFmpegError(Exception):
    """ffprobe/ffmpeg 執行失敗時拋出。"""


class FFmpegGateway:
    """
    負責呼叫 ffprobe 與 ffmpeg CLI 的 gateway。

    所有方法皆以 subprocess 驅動，不假設系統已預裝 ffmpeg；
    若 ffmpeg_path / ffprobe_path 為 None，則使用 PATH 上的執行檔。
    """

    def __init__(
        self,
        ffmpeg_path: str | None = None,
        ffprobe_path: str | None = None,
    ) -> None:
        self._ffmpeg = ffmpeg_path or "ffmpeg"
        self._ffprobe = ffprobe_path or "ffprobe"

    @property
    def ffmpeg_path(self) -> str:
        return self._ffmpeg

    @property
    def ffprobe_path(self) -> str:
        return self._ffprobe

    def update_paths(
        self,
        ffmpeg_path: str | None,
        ffprobe_path: str | None,
    ) -> None:
        """在執行期更新 ffmpeg / ffprobe 路徑。空字串或 None 代表使用系統 PATH。"""
        self._ffmpeg = ffmpeg_path or "ffmpeg"
        self._ffprobe = ffprobe_path or "ffprobe"

    # ------------------------------------------------------------------
    # Probe
    # ------------------------------------------------------------------

    def probe(self, source_path: Path) -> dict:
        """
        以 ffprobe 探測音訊檔，回傳 format/stream 資訊字典。

        Raises
        ------
        FFmpegError
            若 ffprobe 回傳非零退出碼或輸出無法解析為 JSON。
        """
        cmd = [
            self._ffprobe,
            "-v", "error",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(source_path),
        ]
        result = self._run(cmd)
        try:
            return json.loads(result)
        except json.JSONDecodeError as exc:
            raise FFmpegError(f"ffprobe 輸出無法解析：{exc}") from exc

    def get_duration(self, source_path: Path) -> float:
        """回傳音訊長度（秒）。"""
        info = self.probe(source_path)
        try:
            return float(info["format"]["duration"])
        except (KeyError, ValueError) as exc:
            raise FFmpegError(f"無法取得音訊長度：{exc}") from exc

    # ------------------------------------------------------------------
    # Transcode / Export
    # ------------------------------------------------------------------

    def export_pcm(
        self,
        source_path: Path,
        output_path: Path,
        sample_rate: int = 16000,
        channels: int = 1,
    ) -> Path:
        """
        將音訊轉為 16-bit little-endian PCM 原始資料。

        用於 numpy/scipy 處理前的準備步驟。
        """
        cmd = [
            self._ffmpeg, "-y",
            "-i", str(source_path),
            "-ar", str(sample_rate),
            "-ac", str(channels),
            "-f", "s16le",
            str(output_path),
        ]
        self._run(cmd)
        return output_path

    def convert_to_wav(
        self,
        source_path: Path,
        output_path: Path,
    ) -> Path:
        """
        將任意音訊檔（mp3/wav 等）轉為 WAV。

        讓 pydub 可以用 from_wav() 載入而不需要 ffprobe。
        """
        cmd = [
            self._ffmpeg, "-y",
            "-i", str(source_path),
            str(output_path),
        ]
        self._run(cmd)
        return output_path

    def remove_silence(
        self,
        source_path: Path,
        output_path: Path,
        silence_duration_seconds: float,
        silence_thresh_dbfs: float,
    ) -> Path:
        """
        使用 ffmpeg silenceremove filter 快速剔除靜默片段。

        比 pydub 的 split_on_silence（Python 逐幀）快 30-40 倍。

        Parameters
        ----------
        silence_duration_seconds
            超過此秒數的靜默片段才會被移除。
        silence_thresh_dbfs
            靜默閾值（dBFS），低於此音量視為靜默。
            建議傳入 audio.dBFS + offset（相對閾值）。
        """
        thresh = f"{silence_thresh_dbfs:.2f}dB"
        dur = f"{silence_duration_seconds:.3f}"
        af = (
            f"silenceremove="
            f"start_periods=1:start_duration={dur}:start_threshold={thresh}:"
            f"stop_periods=-1:stop_duration={dur}:stop_threshold={thresh}"
        )
        cmd = [
            self._ffmpeg, "-y",
            "-i", str(source_path),
            "-af", af,
            str(output_path),
        ]
        self._run(cmd)
        return output_path

    def export_segment(
        self,
        source_path: Path,
        output_path: Path,
        start_seconds: float,
        end_seconds: float,
        overwrite: bool = True,
    ) -> Path:
        """
        從 source_path 裁切 [start_seconds, end_seconds) 區間，輸出至 output_path。

        若 overwrite=True，使用 -y 強制覆寫既有檔案。
        """
        overwrite_flag = ["-y"] if overwrite else ["-n"]
        duration = end_seconds - start_seconds
        cmd = [
            self._ffmpeg,
            *overwrite_flag,
            "-i", str(source_path),
            "-ss", str(start_seconds),
            "-t", str(duration),
            str(output_path),
        ]
        self._run(cmd)
        return output_path

    def export_from_pcm(
        self,
        pcm_path: Path,
        output_path: Path,
        sample_rate: int,
        channels: int,
        output_format: str,
        start_seconds: float,
        end_seconds: float,
        overwrite: bool = True,
    ) -> Path:
        """
        從 PCM 原始資料中裁切指定區間，輸出為目標格式。
        """
        overwrite_flag = ["-y"] if overwrite else ["-n"]
        duration = end_seconds - start_seconds
        cmd = [
            self._ffmpeg,
            *overwrite_flag,
            "-f", "s16le",
            "-ar", str(sample_rate),
            "-ac", str(channels),
            "-i", str(pcm_path),
            "-ss", str(start_seconds),
            "-t", str(duration),
            "-f", output_format,
            str(output_path),
        ]
        self._run(cmd)
        return output_path

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _run(self, cmd: list[str]) -> str:
        """執行 subprocess 指令，失敗時拋出 FFmpegError。"""
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
            )
            return result.stdout
        except subprocess.CalledProcessError as exc:
            raise FFmpegError(
                f"ffmpeg/ffprobe 執行失敗（exit {exc.returncode}）：{exc.stderr}"
            ) from exc
        except FileNotFoundError as exc:
            raise FFmpegError(f"找不到執行檔：{cmd[0]}") from exc
