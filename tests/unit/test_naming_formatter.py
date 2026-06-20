"""
Unit tests for NamingFormatter token 展開與非法字元清理。

TDD：先撰寫測試，實作完成後應全數通過。
"""

from __future__ import annotations

import pytest

from sonicslicer.application.naming_formatter import NamingFormatter, NamingFormatterError


@pytest.fixture
def formatter():
    return NamingFormatter()


# ---------------------------------------------------------------------------
# Tests: Token Substitution
# ---------------------------------------------------------------------------

class TestTokenSubstitution:
    def test_source_name_token_replaced(self, formatter):
        result = formatter.format("{source_name}_part{index}", "session01", 1, "mp3")
        assert "session01" in result

    def test_index_token_replaced(self, formatter):
        result = formatter.format("{source_name}_part{index}", "file", 3, "wav")
        assert "3" in result

    def test_ext_token_replaced(self, formatter):
        result = formatter.format("{source_name}_{index}.{ext}", "file", 1, "mp3")
        assert result.endswith(".mp3") or "mp3" in result

    def test_full_pattern_expansion(self, formatter):
        result = formatter.format("{source_name}_part{index}", "interview", 2, "wav")
        assert result == "interview_part2"

    def test_build_filename_adds_extension(self, formatter):
        filename = formatter.build_filename("{source_name}_part{index}", "ep01", 1, "mp3")
        assert filename == "ep01_part1.mp3"


# ---------------------------------------------------------------------------
# Tests: Illegal Character Cleaning
# ---------------------------------------------------------------------------

class TestIllegalCharCleaning:
    def test_backslash_replaced(self, formatter):
        result = formatter.format("{source_name}\\{index}", "file", 1, "mp3")
        assert "\\" not in result

    def test_forward_slash_replaced(self, formatter):
        result = formatter.format("{source_name}/{index}", "file", 1, "mp3")
        assert "/" not in result

    def test_colon_replaced(self, formatter):
        result = formatter.format("{source_name}:{index}", "file", 1, "mp3")
        assert ":" not in result

    def test_asterisk_replaced(self, formatter):
        result = formatter.format("{source_name}*{index}", "file", 1, "mp3")
        assert "*" not in result

    def test_question_mark_replaced(self, formatter):
        result = formatter.format("{source_name}?{index}", "file", 1, "mp3")
        assert "?" not in result

    def test_angle_brackets_replaced(self, formatter):
        result = formatter.format("{source_name}<{index}>", "file", 1, "mp3")
        assert "<" not in result
        assert ">" not in result

    def test_pipe_replaced(self, formatter):
        result = formatter.format("{source_name}|{index}", "file", 1, "mp3")
        assert "|" not in result


# ---------------------------------------------------------------------------
# Tests: Validation Errors
# ---------------------------------------------------------------------------

class TestValidationErrors:
    def test_missing_source_name_raises(self, formatter):
        with pytest.raises(NamingFormatterError):
            formatter.validate_pattern("output_{index}")

    def test_missing_index_raises(self, formatter):
        with pytest.raises(NamingFormatterError):
            formatter.validate_pattern("{source_name}_output")

    def test_empty_pattern_raises(self, formatter):
        with pytest.raises(NamingFormatterError):
            formatter.validate_pattern("")

    def test_valid_pattern_passes(self, formatter):
        formatter.validate_pattern("{source_name}_part{index}")  # 不應拋出

    def test_valid_pattern_with_ext_passes(self, formatter):
        formatter.validate_pattern("{source_name}_{index}.{ext}")  # 不應拋出
