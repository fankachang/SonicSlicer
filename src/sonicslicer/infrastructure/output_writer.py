"""
OutputWriter - 將處理後音訊寫入最終輸出檔案的基礎設施模組。
"""

from __future__ import annotations

from pathlib import Path

from sonicslicer.application.naming_formatter import NamingFormatter
from sonicslicer.domain.models import (
    InputAudioFile,
    OutputSegment,
    ProcessingSettings,
    ProcessedAudioArtifact,
    OutputDirectoryMode,
)
from sonicslicer.infrastructure.ffmpeg_gateway import FFmpegGateway
from sonicslicer.infrastructure.filesystem_gateway import FileSystemGateway


class OutputWriter:
    """
    將切段結果寫入最終輸出目錄。

    write() 方法依序：
    1. 決定輸出目錄（source 或 custom）
    2. 以 NamingFormatter 展開每個片段的檔名
    3. 透過 FFmpegGateway 從 PCM 中裁切對應區間並輸出
    4. 更新 OutputSegment.output_path
    """

    def __init__(
        self,
        ffmpeg_gateway: FFmpegGateway,
        fs_gateway: FileSystemGateway,
    ) -> None:
        self._ffmpeg = ffmpeg_gateway
        self._fs = fs_gateway
        self._formatter = NamingFormatter()

    def write(
        self,
        segments: list[OutputSegment],
        audio_file: InputAudioFile,
        settings: ProcessingSettings,
        artifact: ProcessedAudioArtifact,
    ) -> list[Path]:
        """
        將所有片段寫入磁碟。

        Returns
        -------
        list[Path]
            所有成功寫入的輸出檔案路徑。
        """
        output_dir = self._fs.resolve_output_dir(
            source_path=audio_file.source_path,
            output_directory_mode=settings.output_directory_mode.value,
            output_directory=settings.output_directory,
        )

        source_name = audio_file.source_path.stem
        ext = audio_file.extension.lstrip(".")
        output_paths: list[Path] = []

        for segment in segments:
            filename = self._formatter.build_filename(
                pattern=settings.naming_pattern,
                source_name=source_name,
                index=segment.index,
                ext=ext,
            )
            output_path = output_dir / filename

            self._ffmpeg.export_segment(
                source_path=artifact.pcm_path,   # 實際為處理後的 wav
                output_path=output_path,
                start_seconds=segment.start_seconds,
                end_seconds=segment.end_seconds,
                overwrite=settings.overwrite_existing,
            )

            segment.output_path = output_path
            output_paths.append(output_path)

        return output_paths
