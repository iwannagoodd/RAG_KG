from __future__ import annotations

import os
import threading
import wave

try:
    import pyaudio
except Exception:  # pragma: no cover - optional dependency fallback
    pyaudio = None

try:
    import speech_recognition as sr
except Exception:  # pragma: no cover - optional dependency fallback
    sr = None

FORMAT = pyaudio.paInt16 if pyaudio else None
CHANNELS = 1
RATE = 44100
CHUNK = 1024
WAVE_OUTPUT_FILENAME = "./temp/temp_wave_output.wav"


class Audio:
    def __init__(self):
        self.audio = pyaudio.PyAudio() if pyaudio else None
        self.frames = []
        self.recording = False
        self.recording_thread = None

    def start_recording(self):
        if self.audio is None or FORMAT is None:
            return

        self.recording = True
        stream = self.audio.open(
            format=FORMAT,
            channels=CHANNELS,
            rate=RATE,
            input=True,
            frames_per_buffer=CHUNK,
        )
        while self.recording:
            data = stream.read(CHUNK)
            self.frames.append(data)

        stream.stop_stream()
        stream.close()

        os.makedirs(os.path.dirname(WAVE_OUTPUT_FILENAME), exist_ok=True)
        wf = wave.open(WAVE_OUTPUT_FILENAME, "wb")
        wf.setnchannels(CHANNELS)
        wf.setsampwidth(self.audio.get_sample_size(FORMAT))
        wf.setframerate(RATE)
        wf.writeframes(b"".join(self.frames))
        wf.close()

    def stop_recording(self):
        self.recording = False

    def recognize_audio(self) -> str:
        if sr is None or not os.path.exists(WAVE_OUTPUT_FILENAME):
            return ""
        recognizer = sr.Recognizer()
        with sr.AudioFile(WAVE_OUTPUT_FILENAME) as source:
            audio_data = recognizer.record(source)
            try:
                return recognizer.recognize_google(audio_data, language="zh-CN")
            except Exception:
                return ""

    def start(self):
        if self.audio is None or FORMAT is None:
            return
        if not self.recording:
            self.recording_thread = threading.Thread(target=self.start_recording)
            self.recording_thread.start()

    def stop(self):
        if self.recording:
            self.stop_recording()
            self.recording_thread.join()
            text = self.recognize_audio()
            if os.path.exists(WAVE_OUTPUT_FILENAME):
                os.remove(WAVE_OUTPUT_FILENAME)
            self.frames = []
            self.recording = False
            self.recording_thread = None
            return text
        return ""

