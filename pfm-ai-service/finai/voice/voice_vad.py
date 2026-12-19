"""CPU Silero inference and bounded PCM segmentation."""
from collections import deque
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import wave

RATE = 16000
SAMPLES = 512
FRAME_BYTES = SAMPLES * 2
FRAME_MS = 32
MODEL_SHA256 = "1a153a22f4509e292a94e67d6f9b85e8deb25b4988682b7e174c65279d8788e3"


class Silero:
    def __init__(self):
        import numpy as np
        import onnxruntime as ort

        model = (Path(__file__).resolve().parents[2] / "models" / "silero-v6.2.2.onnx").read_bytes()
        if sha256(model).hexdigest() != MODEL_SHA256:
            raise ValueError("silero_checksum")
        options = ort.SessionOptions()
        options.intra_op_num_threads = options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(model, options, providers=["CPUExecutionProvider"])
        self.np = np
        self.rate = np.array(RATE, dtype=np.int64)
        # Warm up and check the model signature before admission.
        self.frame(bytes(FRAME_BYTES), self.initial())

    def initial(self):
        return (self.np.zeros((2, 1, 128), dtype=self.np.float32),
                self.np.zeros(64, dtype=self.np.float32))

    def frame(self, pcm, memory):
        state, context = memory
        signal = self.np.frombuffer(pcm, dtype="<i2").astype(self.np.float32) / 32768
        source = self.np.concatenate((context, signal)).reshape(1, 576)
        probability, next_state = self.session.run(None, {"input": source, "state": state, "sr": self.rate})
        if next_state.shape != (2, 1, 128):
            raise ValueError("silero_signature")
        return float(probability.item()), (next_state, signal[-64:].copy())


@dataclass(frozen=True)
class Boundaries:
    pre: int = 10
    onset: int = 7
    end: int = 22
    high: float = .5
    low: float = .35
    limit: int = 937


class Segmenter:
    def __init__(self, settings):
        self.cfg = settings
        self.pre = deque(maxlen=settings.pre)
        self.candidate = []
        self.recording = None
        self.quiet = 0
        self.wait_for_silence = False

    def feed(self, pcm, probability):
        """Return onset, detached PCM and endpoint reason for this frame."""
        cfg = self.cfg
        if self.wait_for_silence:
            self.quiet = self.quiet + 1 if probability < cfg.low else 0
            if self.quiet >= cfg.end:
                self.wait_for_silence = False
                self.quiet = 0
            return False, None, None

        started = False
        if self.recording is None:
            if probability < cfg.high:
                self.pre.extend(self.candidate)
                self.candidate.clear()
                self.pre.append(pcm)
                return False, None, None
            self.candidate.append(pcm)
            if len(self.candidate) < cfg.onset:
                return False, None, None
            self.recording = [*self.pre, *self.candidate]
            self.pre.clear()
            self.candidate.clear()
            started = True
        else:
            self.recording.append(pcm)
            self.quiet = self.quiet + 1 if probability < cfg.low else 0

        reason = None
        if len(self.recording) >= cfg.limit:
            reason = "max_duration"
            self.wait_for_silence = True
        elif self.quiet >= cfg.end:
            reason = "silence"
            # Keep the most recent quiet frames available for a closely following onset,
            # but transfer them to the new turn rather than duplicating PCM.
            tail = min(cfg.pre, self.quiet)
            if tail:
                self.pre.extend(self.recording[-tail:])
                del self.recording[-tail:]
        if reason:
            audio, self.recording = self.recording, None
            self.quiet = 0
            return started, audio, reason
        return started, None, None


def make_wav(frames):
    with BytesIO() as stream:
        with wave.open(stream, "wb") as writer:
            writer.setparams((1, 2, RATE, len(frames) * SAMPLES, "NONE", "not compressed"))
            writer.writeframes(b"".join(frames))
        return stream.getvalue()
