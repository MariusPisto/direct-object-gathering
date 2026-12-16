"""
The whole mission in one tree (no ROS dependency).

Map ready -> record start -> learn the object shown to the camera -> visit the clicked
positions until the camera sees that object there -> dance -> return to start.
"""

import os

from dog import behaviours as bh
from dog.trees.build_map import create_tree as create_build_map
from dog.trees.dance import create_dance
from py_trees.composites import Selector, Sequence
from py_trees.decorators import FailureIsRunning


def map_saved(config):
    return os.path.exists(os.path.expanduser(config.map_path) + '.yaml')


def create_mission(robot, config):
    """
    Build the mission tree; config is a build_map.MapConfig.

    Mission (sequence)
      Map ready (selector)
        Saved map: map saved? -> localise at (0, 0, 0)
        Build map: the build_map tree (explore, save the map, return to start)
      record start pose -> navigation active? -> learn target
      Until found: next position -> go there -> look around -> target? (failure: try the next)
      dance -> return to start
    """
    start = bh.RecordPose('Record start pose', robot)
    target = bh.WaitForDetection('Learn target', robot)
    position = bh.NextPosition('Next position', robot)
    look = bh.LookAround('Look around', robot)
    return Sequence('Mission', memory=True, children=[
        Selector('Map ready', memory=True, children=[
            Sequence('Saved map', memory=True, children=[
                bh.Check('Map saved?', lambda: map_saved(config)),
                # shortcut: assumes the robot starts where the map was built from (0, 0, 0);
                # otherwise correct it with "2D Pose Estimate" in RViz or Foxglove.
                bh.SetInitialPose('Localise', robot, (0.0, 0.0, 0.0)),
            ]),
            create_build_map(robot, config),
        ]),
        start,
        bh.WaitUntil('Navigation active?', lambda: robot.navigation_active()),
        target,
        FailureIsRunning(name='Until found', child=Sequence(
            'Check next position', memory=True, children=[
                position,
                bh.Request('Go to position', lambda: robot.go_to(position.pose)),
                look,
                bh.Check('Target?', lambda: target.seen[0] in look.seen),
            ])),
        create_dance(robot),
        bh.Request('Return to start', lambda: robot.go_to(start.pose)),
    ])
