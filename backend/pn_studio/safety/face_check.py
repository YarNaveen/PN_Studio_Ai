"""Face-drift check: is the face in the AI clip still the SAME person as in the photo?

Uses OpenCV's free models (Apache-2.0, from opencv_zoo):
  - YuNet  : face detection
  - SFace  : face embedding (128-d), compared with cosine similarity
Models (~40 MB) are downloaded once into data/models/ (git-ignored).

Rule: compare the largest face in the source photo with the largest face in several frames
of the clip. The clip passes only if EVERY sampled frame is >= threshold.
If the photo has no face, the check passes (nothing to protect).
If the models are unavailable, `available` is False and the pipeline must NOT trust AI clips.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from pn_studio.core.logging import get_logger

log = get_logger(__name__)

YUNET_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/"
    "face_detection_yunet_2023mar.onnx"
)
SFACE_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/face_recognition_sface/"
    "face_recognition_sface_2021dec.onnx"
)


@dataclass
class FaceCheckResult:
    passed: bool
    score: float | None  # lowest similarity across frames (None = no face in photo)
    frames_checked: int
    reason: str = ""


def ensure_models(models_dir: Path) -> tuple[Path, Path]:
    from pn_studio.core.download import download

    yunet = download(YUNET_URL, models_dir / "face_detection_yunet_2023mar.onnx")
    sface = download(SFACE_URL, models_dir / "face_recognition_sface_2021dec.onnx")
    return yunet, sface


class FaceChecker:
    def __init__(self, models_dir: Path, threshold: float = 0.45, auto_download: bool = True):
        self.threshold = threshold
        self.available = False
        try:
            import cv2

            if auto_download:
                yunet, sface = ensure_models(models_dir)
            else:
                yunet = models_dir / "face_detection_yunet_2023mar.onnx"
                sface = models_dir / "face_recognition_sface_2021dec.onnx"
            self._cv2 = cv2
            self._detector = cv2.FaceDetectorYN.create(str(yunet), "", (320, 320), 0.7)
            self._recognizer = cv2.FaceRecognizerSF.create(str(sface), "")
            self.available = True
        except Exception as exc:  # missing cv2 / models / blocked DLL
            log.warning("face check unavailable: %s", exc)

    # ---------------------------------------------------------------- helpers
    def _largest_face_feature(self, bgr: np.ndarray) -> np.ndarray | None:
        h, w = bgr.shape[:2]
        scale = 640 / max(h, w) if max(h, w) > 640 else 1.0
        if scale != 1.0:
            bgr = self._cv2.resize(bgr, (int(w * scale), int(h * scale)))
            h, w = bgr.shape[:2]
        self._detector.setInputSize((w, h))
        _, faces = self._detector.detect(bgr)
        if faces is None or len(faces) == 0:
            return None
        face = max(faces, key=lambda f: f[2] * f[3])
        aligned = self._recognizer.alignCrop(bgr, face)
        return self._recognizer.feature(aligned)

    def _similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        return float(self._recognizer.match(a, b, self._cv2.FaceRecognizerSF_FR_COSINE))

    def _read_frames(self, clip: Path, samples: int) -> list[np.ndarray]:
        cap = self._cv2.VideoCapture(str(clip))
        total = int(cap.get(self._cv2.CAP_PROP_FRAME_COUNT)) or 0
        frames: list[np.ndarray] = []
        if total <= 0:
            ok, frame = cap.read()
            while ok:
                frames.append(frame)
                ok, frame = cap.read()
            cap.release()
            step = max(1, len(frames) // samples)
            return frames[::step][:samples]
        for i in range(samples):
            idx = int((i + 1) * (total - 1) / samples)
            cap.set(self._cv2.CAP_PROP_POS_FRAMES, idx)
            ok, frame = cap.read()
            if ok:
                frames.append(frame)
        cap.release()
        return frames

    # ------------------------------------------------------------------ public
    def photo_has_face(self, photo: Path) -> bool:
        if not self.available:
            return False
        img = self._cv2.imread(str(photo))
        return img is not None and self._largest_face_feature(img) is not None

    def check(self, photo: Path, clip: Path, samples: int = 5) -> FaceCheckResult:
        if not self.available:
            return FaceCheckResult(False, None, 0, "face check unavailable")
        img = self._cv2.imread(str(photo))
        if img is None:
            return FaceCheckResult(False, None, 0, "cannot read photo")
        ref = self._largest_face_feature(img)
        if ref is None:
            # Can't verify a face we can't find (maybe small or turned away) -> not safe.
            return FaceCheckResult(False, None, 0, "no face to verify")
        scores: list[float] = []
        for frame in self._read_frames(clip, samples):
            feat = self._largest_face_feature(frame)
            scores.append(0.0 if feat is None else self._similarity(ref, feat))
        if not scores:
            return FaceCheckResult(False, 0.0, 0, "cannot read clip")
        low = min(scores)
        passed = low >= self.threshold
        return FaceCheckResult(passed, round(low, 3), len(scores), "ok" if passed else "face drift")
