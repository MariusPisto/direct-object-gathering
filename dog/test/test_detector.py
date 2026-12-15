"""Decode a hand-made YOLOv8 output."""

from dog.detector import decode
import numpy as np


def proposal(cx, cy, w, h, class_id, score):
    column = np.zeros(8, np.float32)
    column[:4] = cx, cy, w, h
    column[4 + class_id] = score
    return column


def test_decode_keeps_best_box_per_class():
    output = np.column_stack([
        proposal(160, 160, 64, 32, 0, 0.9),   # mouse
        proposal(162, 160, 64, 32, 0, 0.8),   # same mouse: removed by NMS
        proposal(160, 160, 64, 32, 1, 0.7),   # pen at the same place: kept
        proposal(40, 40, 10, 10, 3, 0.3),     # bottle below the threshold
    ])
    found = decode(output, 0.5, 0.5)
    assert [(name, round(score, 2)) for name, score, *_ in found] == [('mouse', 0.9), ('pen', 0.7)]
    assert np.allclose(found[0][2:], [0.4, 0.45, 0.6, 0.55])
    assert all(type(value) is float for value in found[0][1:])


def test_decode_nothing():
    assert decode(np.zeros((8, 2100), np.float32), 0.5, 0.5) == []
