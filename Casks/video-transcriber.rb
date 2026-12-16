cask "video-transcriber" do
  version "0.1.0"
  # Po pierwszym buildzie w GitHub Actions wklej tutaj sumę SHA256 z opisu Release
  sha256 :no_check

  # Podmień <TWOJ-NICK-GITHUB> na swoją nazwę użytkownika na GitHubie
  url "https://github.com/Szymon-Skazinski/video-transcriber/releases/download/v#{version}/VideoTranscriber-macos-arm64.zip"
  name "Video Transcriber"
  desc "GUI wrapper for FFmpeg (MP3 conversion) and local Whisper transcription"
  homepage "https://github.com/<TWOJ-NICK-GITHUB>/video-transcriber"

  depends_on formula: "ffmpeg"
  depends_on arch: :arm64

  app "VideoTranscriber.app"

  postflight do
    # Usuwa flagę kwarantanny Gatekeepera dla aplikacji bez płatnego podpisu Apple Developer
    system_command "/usr/bin/xattr",
                   args: ["-cr", "#{appdir}/VideoTranscriber.app"],
                   sudo: false
  end

  caveats <<~EOS
    Aplikacja korzysta z lokalnego silnika faster-whisper.
    Przy pierwszym uruchomieniu transkrypcji wybrany model Whisper zostanie pobrany automatycznie.
  EOS
end
