"""
SonicSlicer 應用層參數驗證器。

驗證 BatchJobRequest 的所有欄位，確保在開始處理前阻擋不合法輸入。
"""

from __future__ import annotations

from pathlib import Path


class ValidationError(Exception):
    """驗證失敗時拋出，包含欄位與訊息對應。"""

    def __init__(self, errors: dict[str, str]) -> None:
        self.errors = errors
        super().__init__(str(errors))


SUPPORTED_EXTENSIONS = {".mp3", ".wav"}


def validate_batch_job_request(request) -> None:
    """
    驗證 BatchJobRequest 的所有欄位。

    Parameters
    ----------
    request : BatchJobRequest
        待驗證的請求物件。

    Raises
    ------
    ValidationError
        若有任何欄位不合法，包含 field → message 對應。
    """
    errors: dict[str, str] = {}

    # 檔案清單
    if not request.files:
        errors["files"] = "至少需要 1 個輸入檔案"
    else:
        invalid_files = []
        missing_files = []
        for fp in request.files:
            p = Path(fp)
            if p.suffix.lower() not in SUPPORTED_EXTENSIONS:
                invalid_files.append(str(p.name))
            elif not p.exists():
                missing_files.append(str(fp))
        if invalid_files:
            errors["files.format"] = f"不支援的格式：{', '.join(invalid_files)}，僅支援 .mp3 與 .wav"
        if missing_files:
            errors["files.missing"] = f"檔案不存在：{', '.join(missing_files)}"

    s = request.settings

    # 靜默閾值
    if not isinstance(s.silence_threshold_seconds, (int, float)) or s.silence_threshold_seconds <= 0:
        errors["settings.silence_threshold_seconds"] = "靜默閾值必須為正數"

    # 切段長度
    if not isinstance(s.segment_length_minutes, (int, float)) or s.segment_length_minutes <= 0:
        errors["settings.segment_length_minutes"] = "切段長度必須為正數（分鐘）"

    # 重疊秒數
    if not isinstance(s.overlap_seconds, (int, float)) or s.overlap_seconds < 0:
        errors["settings.overlap_seconds"] = "重疊秒數必須 >= 0"
    elif (
        isinstance(s.segment_length_minutes, (int, float))
        and s.segment_length_minutes > 0
        and s.overlap_seconds >= s.segment_length_minutes * 60
    ):
        errors["settings.overlap_seconds"] = (
            "重疊秒數必須小於切段長度（秒），"
            f"目前 overlap={s.overlap_seconds}s >= segment={s.segment_length_minutes * 60}s"
        )

    # 去噪強度（dB）
    if not isinstance(s.noise_reduction_db, (int, float)) or not (5 <= s.noise_reduction_db <= 30):
        errors["settings.noise_reduction_db"] = "去噪強度必須在 5 至 30 dB 之間"

    # 輸出目錄
    if s.output_directory_mode == "custom_directory":
        if not s.output_directory:
            errors["settings.output_directory"] = "自訂輸出目錄模式下必須指定 output_directory"

    # 命名格式
    if not s.naming_pattern:
        errors["settings.naming_pattern"] = "命名格式不可為空"
    else:
        missing_tokens = []
        if "{source_name}" not in s.naming_pattern:
            missing_tokens.append("{source_name}")
        if "{index}" not in s.naming_pattern:
            missing_tokens.append("{index}")
        if missing_tokens:
            errors["settings.naming_pattern"] = (
                f"命名格式必須包含：{', '.join(missing_tokens)}"
            )

    # 併發上限
    if not isinstance(request.max_concurrency, int) or not (1 <= request.max_concurrency <= 8):
        errors["max_concurrency"] = "max_concurrency 必須為 1 至 8 的整數"

    if errors:
        raise ValidationError(errors)
