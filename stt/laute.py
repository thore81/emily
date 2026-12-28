"""Does a word sound right, or was it read the German way? (only Lautmodell needs packages and a model)

Input is the output of a phoneme recogniser: one row of log probabilities per time step. The whole recording is
scored twice (CTC forward algorithm): against the accepted pronunciations and against the expected German reading
("k-nife"). The difference is the margin: positive = sounds right, negative = German reading. A German accent is
part of the accepted pronunciations in app/emily/aussprache_woerter.json (v for w, t for d at the end, ...), so it does
not count as wrong. The fit tells whether the recording is this word at all.
"""
from __future__ import annotations

import itertools
import json
import math
import os
from collections.abc import Sequence
from pathlib import Path

MINUS = -math.inf
MAX_FOLGEN = 200  # per word; the word list needs far fewer
QUELLE = "onnx-community/wav2vec2-lv-60-espeak-cv-ft-ONNX"  # Apache 2.0, from facebook/wav2vec2-lv-60-espeak-cv-ft
FASSUNG = "c69750f5043e5e1f8a71ab95dd3b98338c280c92"
DATEI = os.environ.get("LAUT_DATEI", "onnx/model_int8.onnx")  # 318 MB; onnx/model.onnx = full precision, 1.26 GB


def _plus(a: float, b: float) -> float:
    """log(exp(a) + exp(b))"""
    if a < b:
        a, b = b, a
    return a if b == MINUS else a + math.log1p(math.exp(b - a))


def ctc(logp: Sequence[Sequence[float]], folge: Sequence[int], leer: int = 0) -> float:
    """Log probability that the recording contains exactly this sequence of sounds."""
    zustaende = [leer]
    for laut in folge:
        zustaende += [laut, leer]
    alt = [MINUS] * len(zustaende)
    alt[0] = 0.0
    for t, zeile in enumerate(logp):
        neu = []
        for i, z in enumerate(zustaende):
            if t == 0:
                p = 0.0 if i <= 1 else MINUS
            else:
                p = alt[i]
                if i >= 1:
                    p = _plus(p, alt[i - 1])
                if i >= 2 and z != leer and z != zustaende[i - 2]:
                    p = _plus(p, alt[i - 2])
            neu.append(p + zeile[z])
        alt = neu
    return _plus(alt[-1], alt[-2]) if len(alt) > 1 else alt[-1]


def folgen(ipa: str, vokabular: dict[str, int]) -> list[list[int]]:
    """"l ɪ s ə|- n" -> all sound sequences as ids; "-" = the sound may be missing."""
    stellen = [stelle.split("|") for stelle in ipa.split()]
    fehlt = [laut for stelle in stellen for laut in stelle if laut != "-" and laut not in vokabular]
    if fehlt:
        raise ValueError(f"Das Modell kennt diese Laute nicht: {' '.join(fehlt)}")
    if math.prod(len(stelle) for stelle in stellen) > MAX_FOLGEN:
        raise ValueError("Zu viele Formen")
    return [[vokabular[laut] for laut in folge if laut != "-"] for folge in itertools.product(*stellen)]


def bewerte(logp: Sequence[Sequence[float]], gut: str, lesart: str, vokabular: dict[str, int],
            leer: int = 0) -> tuple[float, float]:
    """(margin, fit) of a recording. Margin: > 0 sounds right, < 0 the German reading fits better. Fit: how much
    worse the better of the two is than whatever the model heard; about 0 = this word, far below 0 = another word."""
    a, b = (max(ctc(logp, f, leer) for f in folgen(ipa, vokabular)) for ipa in (gut, lesart))
    if max(a, b) == MINUS:
        return 0.0, -1000.0  # recording too short for both
    return max(-1000.0, min(1000.0, a - b)), max(a, b) - sum(max(zeile) for zeile in logp)


def laden(ordner: Path) -> None:
    """Downloads the model once (the only step with internet access)."""
    from huggingface_hub import hf_hub_download
    for datei in (DATEI, "vocab.json"):
        hf_hub_download(QUELLE, datei, revision=FASSUNG, local_dir=ordner)


class Lautmodell:
    """Phoneme recogniser on the processor. Audio: 16 kHz mono float32, as from server.decode."""

    def __init__(self, ordner: Path, threads: int) -> None:
        import onnxruntime
        opt = onnxruntime.SessionOptions()
        opt.intra_op_num_threads = threads
        self.netz = onnxruntime.InferenceSession(ordner / DATEI, opt, providers=["CPUExecutionProvider"])
        self.vokabular = json.loads((ordner / "vocab.json").read_text("utf-8"))
        self.leer = self.vokabular["<pad>"]
        self.eingang = self.netz.get_inputs()[0].name

    def bewerte(self, audio, gut: str, lesart: str) -> tuple[float, float]:
        import numpy as np
        audio = (audio - audio.mean()) / np.sqrt(audio.var() + 1e-7)  # as the model was trained
        x = self.netz.run(None, {self.eingang: audio[None].astype(np.float32)})[0][0].astype(np.float64)
        x -= x.max(axis=1, keepdims=True)
        x -= np.log(np.exp(x).sum(axis=1, keepdims=True))
        return bewerte(x.tolist(), gut, lesart, self.vokabular, self.leer)
