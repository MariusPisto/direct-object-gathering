"""Patrol mission: tree structure and settings (no ROS dependency)."""

from dataclasses import dataclass
import os

from dog import behaviours as bh
from py_trees.composites import Sequence
import yaml


@dataclass
class PatrolConfig:
    resources_dir: str  # holds map.yaml, map.pgm and positions.yaml
    tick_period: float


def load_positions(path):
    """Read positions.yaml: return (start, [positions]), each pose as (x, y, yaw)."""
    with open(os.path.expanduser(path)) as file:
        data = yaml.safe_load(file)

    def pose(entry):
        return (float(entry['x']), float(entry['y']), float(entry.get('yaw', 0.0)))

    return pose(data['start']), [pose(entry) for entry in data['positions']]


def create_patrol_tree(robot, config):
    """
    Build the patrol tree.

    Patrol (sequence)
      set initial pose -> navigation active? -> go to position 1 -> ... -> go to position N
      -> return to start
    """
    start, positions = load_positions(os.path.join(config.resources_dir, 'positions.yaml'))
    return Sequence('Patrol', memory=True, children=[
        bh.SetInitialPose('Set initial pose', robot, start),
        bh.WaitUntil('Navigation active?', lambda: robot.navigation_active()),
        *[bh.Request(f'Go to position {number}', lambda pose=pose: robot.go_to(pose))
          for number, pose in enumerate(positions, start=1)],
        bh.Request('Return to start', lambda: robot.go_to(start)),
    ])
