from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Protocol


@dataclass(frozen=True)
class UrlSourceConfig:
    """Configuration prepared for Stage 2: downloading video from an authenticated website."""

    url: str
    username: Optional[str] = None
    cookies_file: Optional[Path] = None


class VideoDownloader(Protocol):
    """
    Extension point for Stage 2.
    Implementations (e.g. Playwright + yt-dlp / direct HLS/MP4 extractor) will log in,
    resolve the video URL on the target page structure, and download it locally
    before passing the resulting file Path to FFmpeg / Whisper.
    """

    def download(
        self,
        config: UrlSourceConfig,
        target_dir: Path,
        on_status: Optional[Callable[[str], None]] = None,
        on_progress: Optional[Callable[[int], None]] = None,
        is_cancelled: Optional[Callable[[], bool]] = None,
    ) -> Path:
        ...
