"""Post-hoc speech protection selected on MECRA 1–3."""
import json

import numpy as np

FRAME_HZ = 100
ASR_RATE = 16000
LONGEST_VOICED_GAP_S = 1.04
QUIET_SHARE = 0.5
PAD = 3
ISLAND = 5
BRIDGE = 3


def runs(mask):
    return np.flatnonzero(np.diff(mask, prepend=False, append=False)).reshape(-1, 2)


def apply(units, work):
    """Keep protected spans without modifying the frozen decisions."""
    threshold = json.loads((work/"energy.json").read_text())["threshold"]
    if threshold is None or not any(unit["pred"] for unit in units):
        return units, 0.

    signal = np.memmap(work/"mono.f32", dtype="<f4", mode="r")
    width = ASR_RATE // FRAME_HZ
    frames = signal[:len(signal)//width*width].reshape(-1, width)
    db = 10 * np.log10(np.einsum("ij,ij->i", frames, frames) / width + 1e-18)
    voiced = db > threshold
    return protect(units, voiced)


def protect(units, voiced):
    result = []
    protected_seconds = 0.
    for unit in units:
        if not unit["pred"]:
            result.append(unit)
            continue

        start, end = unit["src_start_s"], unit["src_end_s"]
        if unit["kind"] != "word":
            if end - start > LONGEST_VOICED_GAP_S:
                result.append(dict(unit, pred=0))
                protected_seconds += end - start
            else:
                result.append(unit)
            continue

        inside = voiced[round(start * FRAME_HZ):round(end * FRAME_HZ)].copy()
        if not len(inside) or 1 - inside.mean() < QUIET_SHARE:
            result.append(unit)
            continue

        for i, j in runs(~inside):
            if i and j < len(inside) and j - i <= BRIDGE:
                inside[i:j] = True
        islands = []
        for i, j in runs(inside):
            if j - i < ISLAND:
                continue
            i, j = max(0, i - PAD), min(len(inside), j + PAD)
            if islands and i <= islands[-1][1]:
                islands[-1][1] = j
            else:
                islands.append([i, j])

        cursor = start
        for i, j in islands:
            left = min(end, max(start + i / FRAME_HZ, cursor))
            right = min(end, start + j / FRAME_HZ)
            if left > cursor:
                result.append(dict(unit, src_start_s=cursor, src_end_s=left))
            if right > left:
                result.append(dict(unit, pred=0, src_start_s=left, src_end_s=right))
                protected_seconds += right - left
            cursor = max(left, right)
        if cursor < end - 1e-9:
            result.append(dict(unit, src_start_s=cursor))
    return result, protected_seconds


def receipt(enabled, seconds):
    return dict(name="speech_protection", enabled=enabled,
                longest_voiced_gap_s=LONGEST_VOICED_GAP_S, quiet_share=QUIET_SHARE,
                pad_ms=PAD * 10, min_voiced_ms=ISLAND * 10, bridge_ms=BRIDGE * 10,
                frame_ms=10, protected_seconds=sum(seconds), protected_seconds_by_track=seconds)
