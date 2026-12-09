"""Dance mission: tree structure (no ROS dependency)."""

import math

from dog import behaviours as bh
from py_trees.composites import Sequence

# Relative turns in radians: wiggle left-right-left, then a full turn.
DANCE_MOVES = (0.5, -1.0, 1.0, -0.5, 2.0 * math.pi)


def create_dance(robot):
    """Build the dance: one Nav2 spin per move, in order."""
    return Sequence('Dance', memory=True, children=[
        bh.Request(f'Spin {angle:+.2f} rad', lambda angle=angle: robot.spin(angle))
        for angle in DANCE_MOVES
    ])
