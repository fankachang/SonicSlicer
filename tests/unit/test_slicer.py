"""
Unit tests for Slicer 切段與重疊計算邏輯。

TDD：先撰寫測試，實作完成後應全數通過。
"""

from __future__ import annotations

import pytest

from sonicslicer.domain.models import (
    ProcessedAudioArtifact,
    ProcessingSettings,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def settings_10min_10sec():
    """切段 10 分鐘，重疊 10 秒。"""
    return ProcessingSettings(
        silence_threshold_seconds=2.0,
        segment_length_minutes=10.0,
        overlap_seconds=10.0,
    )


def make_artifact(duration_seconds: float, sample_rate: int = 16000) -> ProcessedAudioArtifact:
    return ProcessedAudioArtifact(
        source_file_id="test-file",
        sample_rate=sample_rate,
        channels=1,
        duration_seconds=duration_seconds,
    )


# ---------------------------------------------------------------------------
# Tests: Fixed Segments
# ---------------------------------------------------------------------------

class TestFixedSegments:
    def test_exact_one_segment(self, settings_10min_10sec):
        """9 分鐘音訊 → 1 段（短於切段長度仍輸出）。"""
        from sonicslicer.domain.slicer import Slicer

        artifact = make_artifact(9 * 60)
        slicer = Slicer()
        segments = slicer.slice(artifact, settings_10min_10sec)

        assert len(segments) == 1
        assert segments[0].index == 1
        assert segments[0].start_seconds == 0.0
        assert segments[0].end_seconds == pytest.approx(9 * 60)

    def test_exact_two_segments(self, settings_10min_10sec):
        """10 分鐘音訊（切 10 分鐘）→ 1 段（恰好一段）。"""
        from sonicslicer.domain.slicer import Slicer

        artifact = make_artifact(10 * 60)
        slicer = Slicer()
        segments = slicer.slice(artifact, settings_10min_10sec)

        assert len(segments) == 1

    def test_26_minutes_yields_3_segments(self, settings_10min_10sec):
        """
        26 分鐘音訊，切段 10 分鐘，重疊 10 秒。

        spec US2 scenario 1：應輸出 3 個片段。
        segment_length = 600s, overlap = 10s, step = 590s
        seg1: 0   → 600
        seg2: 590 → 1190
        seg3: 1180 → 1560 (剩餘 370s)
        """
        from sonicslicer.domain.slicer import Slicer

        artifact = make_artifact(26 * 60)  # 1560s
        slicer = Slicer()
        segments = slicer.slice(artifact, settings_10min_10sec)

        assert len(segments) == 3

    def test_segment_indices_are_1_based(self, settings_10min_10sec):
        """片段序號必須從 1 開始。"""
        from sonicslicer.domain.slicer import Slicer

        artifact = make_artifact(26 * 60)
        slicer = Slicer()
        segments = slicer.slice(artifact, settings_10min_10sec)

        for i, seg in enumerate(segments):
            assert seg.index == i + 1


# ---------------------------------------------------------------------------
# Tests: Overlap
# ---------------------------------------------------------------------------

class TestOverlap:
    def test_first_segment_has_no_overlap(self, settings_10min_10sec):
        """第一段的 overlap_from_previous_seconds 必須為 0。"""
        from sonicslicer.domain.slicer import Slicer

        artifact = make_artifact(26 * 60)
        slicer = Slicer()
        segments = slicer.slice(artifact, settings_10min_10sec)

        assert segments[0].overlap_from_previous_seconds == 0.0

    def test_second_segment_starts_with_overlap(self, settings_10min_10sec):
        """第二段起始應包含前段結尾的 overlap_seconds 內容。"""
        from sonicslicer.domain.slicer import Slicer

        artifact = make_artifact(26 * 60)  # 1560s
        slicer = Slicer()
        segments = slicer.slice(artifact, settings_10min_10sec)

        seg1 = segments[0]
        seg2 = segments[1]

        # seg2 的起始應為 seg1 結尾 - overlap
        expected_start = seg1.end_seconds - settings_10min_10sec.overlap_seconds
        assert seg2.start_seconds == pytest.approx(expected_start)
        assert seg2.overlap_from_previous_seconds == pytest.approx(10.0)

    def test_all_non_first_segments_have_overlap(self, settings_10min_10sec):
        """除第一段外，所有片段的 overlap_from_previous_seconds 應 == overlap_seconds。"""
        from sonicslicer.domain.slicer import Slicer

        artifact = make_artifact(50 * 60)
        slicer = Slicer()
        segments = slicer.slice(artifact, settings_10min_10sec)

        for seg in segments[1:]:
            assert seg.overlap_from_previous_seconds == pytest.approx(
                settings_10min_10sec.overlap_seconds
            )

    def test_zero_overlap(self):
        """重疊秒數為 0 時，相鄰片段起終點應相連。"""
        from sonicslicer.domain.slicer import Slicer

        settings = ProcessingSettings(
            silence_threshold_seconds=2.0,
            segment_length_minutes=10.0,
            overlap_seconds=0.0,
        )
        artifact = make_artifact(25 * 60)
        slicer = Slicer()
        segments = slicer.slice(artifact, settings)

        for i in range(1, len(segments)):
            assert segments[i].start_seconds == pytest.approx(segments[i - 1].end_seconds)


# ---------------------------------------------------------------------------
# Tests: Tail Segment (不足長度仍輸出)
# ---------------------------------------------------------------------------

class TestTailSegment:
    def test_short_audio_outputs_one_segment(self, settings_10min_10sec):
        """音訊長度短於切段長度時，仍應輸出 1 段（spec FR-009）。"""
        from sonicslicer.domain.slicer import Slicer

        artifact = make_artifact(3 * 60)  # 3 分鐘
        slicer = Slicer()
        segments = slicer.slice(artifact, settings_10min_10sec)

        assert len(segments) == 1

    def test_tail_segment_covers_remaining_content(self, settings_10min_10sec):
        """最後一段應涵蓋剩餘所有內容，end_seconds == duration_seconds。"""
        from sonicslicer.domain.slicer import Slicer

        duration = 26 * 60  # 1560s
        artifact = make_artifact(duration)
        slicer = Slicer()
        segments = slicer.slice(artifact, settings_10min_10sec)

        last_seg = segments[-1]
        assert last_seg.end_seconds == pytest.approx(duration)

    def test_empty_audio_returns_empty_list(self, settings_10min_10sec):
        """duration_seconds == 0 的音訊應回傳空片段清單。"""
        from sonicslicer.domain.slicer import Slicer

        artifact = make_artifact(0.0)
        slicer = Slicer()
        segments = slicer.slice(artifact, settings_10min_10sec)

        assert segments == []

    def test_source_file_id_propagated(self, settings_10min_10sec):
        """所有片段的 source_file_id 應與 artifact 的 source_file_id 相同。"""
        from sonicslicer.domain.slicer import Slicer

        artifact = make_artifact(15 * 60)
        artifact.source_file_id = "my-file-id"
        slicer = Slicer()
        segments = slicer.slice(artifact, settings_10min_10sec)

        for seg in segments:
            assert seg.source_file_id == "my-file-id"
