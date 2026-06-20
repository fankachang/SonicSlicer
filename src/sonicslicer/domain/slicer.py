"""
Slicer - 依分鐘/秒數設定計算連續片段與重疊區間的領域服務。

切段規則（spec FR-008, FR-009）：
- step = segment_length_seconds - overlap_seconds
- seg_n.start = max(0, (n-1) * step)
- seg_n.end = min(duration, seg_n.start + segment_length_seconds)
- 最後一段若剩餘內容 < segment_length，仍輸出（FR-009）
- 若 duration_seconds == 0，回傳空清單
"""

from __future__ import annotations

import uuid

from sonicslicer.domain.models import (
    OutputSegment,
    ProcessedAudioArtifact,
    ProcessingSettings,
)


class Slicer:
    """
    依處理設定計算輸出片段清單。
    """

    def slice(
        self,
        artifact: ProcessedAudioArtifact,
        settings: ProcessingSettings,
    ) -> list[OutputSegment]:
        """
        計算並回傳輸出片段清單。

        Parameters
        ----------
        artifact  : ProcessedAudioArtifact — 去噪靜默剔除後的中間產物
        settings  : ProcessingSettings     — 使用者處理設定

        Returns
        -------
        list[OutputSegment]
            依序排列的片段，index 從 1 開始。
        """
        duration = artifact.duration_seconds
        if duration <= 0:
            return []

        segment_length = settings.segment_length_minutes * 60.0
        overlap = settings.overlap_seconds
        step = segment_length - overlap

        if step <= 0:
            # 防呆：step 不應為 0 或負（驗證器應阻止，這裡是防禦層）
            step = segment_length

        segments: list[OutputSegment] = []
        index = 1
        current_start = 0.0

        while current_start < duration:
            current_end = min(current_start + segment_length, duration)

            overlap_from_prev = 0.0 if index == 1 else overlap

            seg = OutputSegment(
                segment_id=str(uuid.uuid4()),
                source_file_id=artifact.source_file_id,
                index=index,
                start_seconds=current_start,
                end_seconds=current_end,
                overlap_from_previous_seconds=overlap_from_prev,
                format="",  # 由 OutputWriter 補上
            )
            segments.append(seg)

            if current_end >= duration:
                break

            current_start += step
            index += 1

        return segments
