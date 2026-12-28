"""Does a word sound right, or was it read the German way? (only Lautmodell needs packages and a model)

Input is the output of a phoneme recogniser: one row of log probabilities per time step. The whole recording is
scored twice (CTC forward algorithm): against the accepted pronunciations and against the expected German readings
("k-nife"). The difference is the margin: positive = sounds right, negative = German reading. A German accent is
part of the accepted pronunciations (v for w, t for d at the end, ...; app/emily/lesarten.py), so it does not count as
wrong. The fit tells whether the recording is this word at all.
"""
from __future__ import annotations

import itertools
import json
import math
import os
from collections.abc import Sequence
from pathlib import Path

MINUS = -math.inf
MAX_FORMEN = 200  # per word, against endless work
OHNE = "-"
QUELLE = "onnx-community/wav2vec2-lv-60-espeak-cv-ft-ONNX"  # Apache 2.0, from facebook/wav2vec2-lv-60-espeak-cv-ft
FASSUNG = "c69750f5043e5e1f8a71ab95dd3b98338c280c92"
DATEI = os.environ.get("LAUT_DATEI", "onnx/model_int8.onnx")  # 318 MB; onnx/model.onnx = full precision, 1.26 GB


def _plus(a: float, b: float) -> float:
    """log(exp(a) + exp(b))"""
    if a < b:
        a, b = b, a
    return a if b == MINUS else a + math.log1p(math.exp(b - a))


Form = list[frozenset[int]]  # one set of possible sounds per position


def ctc(logp: Sequence[Sequence[float]], form: Sequence[frozenset[int]], leer: int = 0) -> float:
    """Log probability that the recording contains these sounds, one per position (its best choice at any time)."""
    zustaende = [frozenset({leer})]
    for laute in form:
        zustaende += [laute, zustaende[0]]
    alt = [MINUS] * len(zustaende)
    for t, zeile in enumerate(logp):
        neu = []
        for i, z in enumerate(zustaende):
            if t == 0:
                p = 0.0 if i <= 1 else MINUS
            else:
                p = alt[i]
                if i >= 1:
                    p = _plus(p, alt[i - 1])
                if i % 2 and i >= 3 and not z & zustaende[i - 2]:  # the same sound twice needs a pause in between
                    p = _plus(p, alt[i - 2])
            neu.append(p + max(zeile[k] for k in z))
        alt = neu
    return _plus(alt[-1], alt[-2]) if len(alt) > 1 else alt[-1]


def formen(ipa: str, vokabular: dict[str, int]) -> list[Form]:
    """"l ɪ s ə|- n" -> the forms with and without each sound that may be missing ("-"). Sounds the model does not
    know are left out as long as another choice remains."""
    stellen = [stelle.split("|") for stelle in ipa.split()]
    if 2 ** sum(OHNE in stelle for stelle in stellen) > MAX_FORMEN:
        raise ValueError("Zu viele Formen")
    aus = []
    for weg in itertools.product(*((False, True) if OHNE in stelle else (False,) for stelle in stellen)):
        form = [frozenset(vokabular[x] for x in stelle if x in vokabular)
                for stelle, fehlt in zip(stellen, weg, strict=True) if not fehlt]
        if not all(form):
            raise ValueError("Das Modell kennt diese Laute nicht")
        if form:
            aus.append(form)
    return aus


def bewerte(logp: Sequence[Sequence[float]], gut: Sequence[str], lesarten: Sequence[str], vokabular: dict[str, int],
            leer: int = 0) -> tuple[float, float]:
    """(margin, fit) of a recording. Margin: > 0 sounds right, < 0 a German reading fits better. Fit: how much
    worse the better of the two is than whatever the model heard; about 0 = this word, far below 0 = another word."""
    alle = [[f for ipa in teil for f in formen(ipa, vokabular)] for teil in (gut, lesarten)]
    if sum(map(len, alle)) > MAX_FORMEN:
        raise ValueError("Zu viele Formen")
    a, b = (max((ctc(logp, f, leer) for f in teil), default=MINUS) for teil in alle)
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

    def hoere(self, audio) -> list[list[float]]:
        """Log probability of every sound for each time step (about 20 ms)."""
        import numpy as np
        audio = (audio - audio.mean()) / np.sqrt(audio.var() + 1e-7)  # as the model was trained
        x = self.netz.run(None, {self.eingang: audio[None].astype(np.float32)})[0][0].astype(np.float64)
        x -= x.max(axis=1, keepdims=True)
        x -= np.log(np.exp(x).sum(axis=1, keepdims=True))
        return x.tolist()

    def bewerte(self, audio, gut: Sequence[str], lesarten: Sequence[str]) -> tuple[float, float]:
        return bewerte(self.hoere(audio), gut, lesarten, self.vokabular, self.leer)
