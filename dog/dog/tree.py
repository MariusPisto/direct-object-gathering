"""Map-building mission: tree structure and settings (no ROS dependency)."""

from dataclasses import dataclass
import math

from dog import behaviours as bh
from py_trees.composites import Sequence


@dataclass
class MapConfig:
    map_path: str
    tick_period: float


def create_tree(robot, config):
    """Build the mission tree.

    Build map (sequence)
      record start pose -> start exploration -> exploration complete?
      -> save map -> return to start

    Lambdas defer every robot and config access to tick time, so the tree can
    also be built with robot=None and config=None (e.g. by py-trees-render).
    """
    start = bh.RecordPose('Record start pose', robot)
    return Sequence('Build map', memory=True, children=[
        start,
        bh.Request('Start exploration', lambda: robot.start_exploration()),
        bh.WaitUntil('Exploration complete?', lambda: robot.exploration_complete),
        bh.Request('Save map', lambda: robot.save_map(config.map_path)),
        bh.Request('Return to start', lambda: robot.go_to(start.pose)),
    ])


# Relative turns in radians: wiggle left-right-left, then a full turn.
DANCE_MOVES = (0.5, -1.0, 1.0, -0.5, 2.0 * math.pi)


def create_dance(robot):
    """Build the dance: one Nav2 spin per move, in order."""
    return Sequence('Dance', memory=True, children=[
        bh.Request(f'Spin {angle:+.2f} rad', lambda angle=angle: robot.spin(angle))
        for angle in DANCE_MOVES
    ])
