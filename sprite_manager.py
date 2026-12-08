"""Loads extracted sprite frames + manifest, and hands out cached, scaled
QPixmaps plus a QRegion (built from the alpha channel) used for accurate
per-pixel hit-testing / click-through."""
import json
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap, QRegion


class SpriteManager:
    def __init__(self, frames_dir: str, scale: float = 1.8):
        self.frames_dir = frames_dir
        self.scale = scale
        with open(os.path.join(frames_dir, "animations.json")) as f:
            self.manifest = json.load(f)
        self._pix_cache = {}
        self._region_cache = {}
        self._size_cache = {}

    def frame_count(self, anim: str) -> int:
        return len(self.manifest[anim]["frames"])

    def is_loop(self, anim: str) -> bool:
        return self.manifest[anim]["loop"]

    def size(self, anim: str):
        if anim not in self._size_cache:
            m = self.manifest[anim]
            w = max(1, round(m["width"] * self.scale))
            h = max(1, round(m["height"] * self.scale))
            self._size_cache[anim] = (w, h)
        return self._size_cache[anim]

    def _build(self, anim: str, idx: int, flipped: bool):
        m = self.manifest[anim]
        fname = m["frames"][idx]
        path = os.path.join(self.frames_dir, fname)
        img = QImage(path).convertToFormat(QImage.Format_ARGB32)
        w, h = self.size(anim)
        img = img.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        if flipped:
            img = img.mirrored(True, False)
        pix = QPixmap.fromImage(img)
        region = QRegion(pix.mask())
        return pix, region

    def get(self, anim: str, idx: int, flipped: bool = False) -> QPixmap:
        key = (anim, idx, flipped)
        pix = self._pix_cache.get(key)
        if pix is None:
            pix, region = self._build(anim, idx, flipped)
            self._pix_cache[key] = pix
            self._region_cache[key] = region
        return pix

    def get_region(self, anim: str, idx: int, flipped: bool = False) -> QRegion:
        key = (anim, idx, flipped)
        if key not in self._region_cache:
            self.get(anim, idx, flipped)
        return self._region_cache[key]

    def preload_all(self):
        for anim in self.manifest:
            for idx in range(self.frame_count(anim)):
                self.get(anim, idx, False)
                self.get(anim, idx, True)
