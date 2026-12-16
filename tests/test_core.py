from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core.ffmpeg_converter import (
    CancelledError,
    FFmpegError,
    convert_to_mp3,
    find_ffmpeg,
)
from app.core.transcriber import (
    TranscriptSegment,
    TranscriptionError,
    WhisperTranscriber,
    build_srt,
    build_txt,
    format_short_timestamp,
    format_srt_timestamp,
)


class TestTimestampFormatting(unittest.TestCase):
    def test_srt_timestamp_basic(self) -> None:
        self.assertEqual(format_srt_timestamp(0.0), "00:00:00,000")
        self.assertEqual(format_srt_timestamp(1.25), "00:00:01,250")
        self.assertEqual(format_srt_timestamp(3661.5), "01:01:01,500")

    def test_srt_timestamp_no_rounding_overflow(self) -> None:
        # 59.9999 seconds must roll cleanly to 00:01:00,000, never 00:00:60,000
        self.assertEqual(format_srt_timestamp(59.9999), "00:01:00,000")

    def test_srt_timestamp_negative_clamped(self) -> None:
        self.assertEqual(format_srt_timestamp(-2.5), "00:00:00,000")

    def test_short_timestamp(self) -> None:
        self.assertEqual(format_short_timestamp(65.0), "01:05")
        self.assertEqual(format_short_timestamp(3665.0), "01:01:05")


class TestTranscriptBuilders(unittest.TestCase):
    def setUp(self) -> None:
        self.segments = [
            TranscriptSegment(index=1, start=0.0, end=2.4, text="  Pierwsze zdanie. "),
            TranscriptSegment(index=2, start=2.5, end=3.0, text="   "),  # empty skipped
            TranscriptSegment(index=3, start=3.1, end=6.75, text="Drugie zdanie."),
        ]

    def test_build_txt_skips_empty_segments(self) -> None:
        result = build_txt(self.segments)
        self.assertEqual(result, "Pierwsze zdanie.\nDrugie zdanie.\n")

    def test_build_srt_formats_and_renumbers(self) -> None:
        result = build_srt(self.segments)
        expected = (
            "1\n"
            "00:00:00,000 --> 00:00:02,400\n"
            "Pierwsze zdanie.\n"
            "\n"
            "2\n"
            "00:00:03,100 --> 00:00:06,750\n"
            "Drugie zdanie.\n"
        )
        self.assertEqual(result, expected)


class TestFFmpegConverter(unittest.TestCase):
    def test_find_ffmpeg_custom_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_bin = Path(tmp) / "ffmpeg"
            fake_bin.write_text("stub", encoding="utf-8")
            self.assertEqual(find_ffmpeg(str(fake_bin)), str(fake_bin))

    def test_convert_raises_when_ffmpeg_missing(self) -> None:
        with patch("app.core.ffmpeg_converter.find_ffmpeg", return_value=None):
            with self.assertRaises(FFmpegError):
                convert_to_mp3(Path("nonexistent.mp4"), Path("out.mp3"))

    def test_convert_raises_when_input_missing(self) -> None:
        with patch("app.core.ffmpeg_converter.find_ffmpeg", return_value="/usr/bin/ffmpeg"):
            with self.assertRaises(FFmpegError):
                convert_to_mp3(Path("definitely_missing_video.mp4"), Path("out.mp3"))


class TestTranscriberGuards(unittest.TestCase):
    def test_transcribe_raises_when_file_missing(self) -> None:
        transcriber = WhisperTranscriber()
        with self.assertRaises(TranscriptionError):
            transcriber.transcribe(
                media_path=Path("missing_audio.mp3"),
                output_dir=Path("."),
                base_stem="missing_audio",
            )

    def test_transcribe_respects_pre_cancellation(self) -> None:
        transcriber = WhisperTranscriber()
        with tempfile.TemporaryDirectory() as tmp:
            dummy_audio = Path(tmp) / "sample.mp3"
            dummy_audio.write_bytes(b"fake-mp3")
            with self.assertRaises(CancelledError):
                transcriber.transcribe(
                    media_path=dummy_audio,
                    output_dir=Path(tmp),
                    base_stem="sample",
                    is_cancelled=lambda: True,
                )


if __name__ == "__main__":
    unittest.main()
