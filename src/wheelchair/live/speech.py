"""Preloaded 48 kHz mono speech with one interruptible playback slot."""

from __future__ import annotations

import io
import shutil
import subprocess
import sys
import tempfile
import time
import wave
from importlib.resources import files

from .depth import Obstacle

WORDS = {
    "ahead": "Obstacle ahead.",
    "nearLeft": "Close on your left.",
    "nearRight": "Close on your right.",
    "blocked": "Stop. Path blocked.",
    "lost": "Stop. Camera data lost.",
}
RATE = 48000


def load_clip(key: str) -> bytes:
    resource = files(__package__).joinpath("audio").joinpath(key + ".wav")
    with wave.open(io.BytesIO(resource.read_bytes())) as wav:
        if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) != (1, 2, RATE):
            raise ValueError(f"Invalid audio format for {key}")
        return wav.readframes(wav.getnframes())


class AlsaPlayer:
    """Linux fallback for laptops with ALSA utilities but no PortAudio library."""

    def __init__(self):
        self.process = None

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait()
        self.process = None

    def play(self, pcm: bytes):
        self.stop()
        # Give the subprocess a seekable copy. Writing a whole clip to a pipe
        # could block depth processing for the duration of the utterance.
        with tempfile.TemporaryFile() as source:
            source.write(pcm)
            source.seek(0)
            self.process = subprocess.Popen(
                ["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-c", "1", "-r", str(RATE)],
                stdin=source,
                stdout=subprocess.DEVNULL,
            )

    def check(self, finish=False):
        if self.process:
            status = self.process.wait(timeout=3) if finish else self.process.poll()
            if status:
                raise RuntimeError("Warnings unavailable. Check ALSA output")


class Speaker:
    def __init__(self, text_only=False, words=WORDS, *, clip_names=None):
        self.words = words
        names = clip_names or {}
        self.clips = {key: load_clip(names.get(key, key)) for key in words}
        self.text_only = text_only
        self.current = b""
        self.stream = None
        self.alsa = None
        self.underflow = False
        self.last = None
        self.last_at = -10.0

    def __enter__(self):
        if not self.text_only:
            try:
                import sounddevice as sd
            except (ImportError, OSError):
                if not shutil.which("aplay"):
                    raise
                self.alsa = AlsaPlayer()
                print("Using ALSA playback via aplay", file=sys.stderr)
                # Open the output now, even if the first scene produces no cue.
                self.alsa.play(bytes(4800))
                try:
                    self.alsa.check(finish=True)
                finally:
                    self.alsa.stop()
                return self

            self.stream = sd.RawOutputStream(
                samplerate=RATE, channels=1, dtype="int16", blocksize=960, callback=self.render
            )
            self.stream.start()
        return self

    def __exit__(self, *exc):
        if self.alsa:
            self.alsa.stop()
        if self.stream:
            self.stream.close()

    def render(self, output, frames, timing, status):
        # Replace the current clip instead of queuing old directions.
        chunk = self.current
        if chunk and status and status.output_underflow:
            self.underflow = True
        size = frames * 2
        output[:] = chunk[:size].ljust(size, b"\0")
        if self.current is chunk:
            self.current = chunk[size:]

    def cancel(self):
        """Discard the current clip without queuing any replacement."""
        self.current = b""
        if self.alsa:
            self.alsa.stop()

    def say(self, key: str, now: float):
        self.current = self.clips[key]
        if self.alsa:
            self.alsa.play(self.current)
        self.last, self.last_at = key, now
        print(self.words[key], file=sys.stderr, flush=True)

    def check(self):
        if self.alsa:
            self.alsa.check()
        if self.underflow or (self.stream is not None and not self.stream.active):
            raise RuntimeError("Warnings unavailable. Audio output interrupted")

    def update(self, obstacle: Obstacle | None, now: float):
        self.check()
        if obstacle is None:
            return
        key = obstacle.cue
        urgent = key == "blocked" and self.last != "blocked"
        cooldown = 3.5 if self.last == key else 2.0
        if urgent or now - self.last_at >= cooldown:
            self.say(key, now)

    def finish(self):
        if self.alsa:
            self.alsa.check(finish=True)
        if self.stream is not None:
            deadline = time.monotonic() + 3
            while self.current and self.stream.active and time.monotonic() < deadline:
                time.sleep(0.01)
            self.stream.stop()
            if self.current or self.underflow:
                raise RuntimeError("Speech could not finish")
