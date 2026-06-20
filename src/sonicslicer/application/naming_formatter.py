"""
SonicSlicer 命名格式轉譯器。

負責展開 {source_name}、{index}、{ext} token 並清除作業系統非法字元。
"""

from __future__ import annotations

import re


# 作業系統檔名非法字元（Windows 最嚴格，同時涵蓋 macOS/Linux）
_ILLEGAL_CHARS_RE = re.compile(r'[\\/:*?"<>|]')


class NamingFormatterError(Exception):
    """命名格式不合法時拋出。"""


class NamingFormatter:
    """
    將命名樣式展開為實際檔名。

    支援 token：
        {source_name} — 不含副檔名的來源檔名
        {index}       — 1-based 片段序號
        {ext}         — 來源副檔名，不含句點
    """

    REQUIRED_TOKENS = ("{source_name}", "{index}")
    SUPPORTED_TOKENS = ("{source_name}", "{index}", "{ext}")

    def validate_pattern(self, pattern: str) -> None:
        """
        驗證命名格式。

        Raises
        ------
        NamingFormatterError
            若缺少必要 token。
        """
        missing = [t for t in self.REQUIRED_TOKENS if t not in pattern]
        if missing:
            raise NamingFormatterError(
                f"命名格式必須包含：{', '.join(missing)}，目前格式：{pattern!r}"
            )

    def format(
        self,
        pattern: str,
        source_name: str,
        index: int,
        ext: str,
    ) -> str:
        """
        展開命名格式並清除非法字元。

        Parameters
        ----------
        pattern   : str  — 命名格式，如 ``{source_name}_part{index}``
        source_name : str — 來源檔名（不含副檔名）
        index     : int  — 1-based 片段序號
        ext       : str  — 副檔名，不含句點（如 ``mp3``）

        Returns
        -------
        str
            展開且已清除非法字元的檔名（**不含**副檔名）。
        """
        self.validate_pattern(pattern)

        result = pattern
        result = result.replace("{source_name}", source_name)
        result = result.replace("{index}", str(index))
        result = result.replace("{ext}", ext)

        # 清除非法字元
        result = _ILLEGAL_CHARS_RE.sub("_", result)

        # 移除前後空白
        result = result.strip()

        if not result:
            raise NamingFormatterError("展開後的檔名為空，請檢查命名格式")

        return result

    def build_filename(
        self,
        pattern: str,
        source_name: str,
        index: int,
        ext: str,
    ) -> str:
        """
        回傳含副檔名的完整檔名。

        ext 會被加上句點分隔符。
        """
        base = self.format(pattern, source_name, index, ext)
        return f"{base}.{ext}"
