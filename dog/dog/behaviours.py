"""
Leaf behaviours of the missions (no ROS dependency).

They only use the robot object, which provides pose(), exploration_complete,
start_exploration(), save_map(path), go_to(pose), spin(angle),
set_initial_pose(pose), navigation_active(), positions (list of (x, y, yaw)),
now() (seconds) and seen_since(time) (classes of the first camera message
received after time, best first; None before one arrives). Requests return None
while their server is not available, otherwise a future whose result() is
True on success.
"""

import math

from py_trees.behaviour import Behaviour
from py_trees.common import Status

TOGGLE_RADIUS = 0.3  # m: a click this close to a position removes it


def toggle_position(positions, x, y):
    """Add (x, y) as a position, or remove the position it was clicked on."""
    for position in positions:
        if math.hypot(position[0] - x, position[1] - y) < TOGGLE_RADIUS:
            positions.remove(position)
            return
    positions.append((x, y, 0.0))


class RecordPose(Behaviour):
    """Remember where the robot is; RUNNING until its pose is known."""

    def __init__(self, name, robot):
        super().__init__(name)
        self.robot = robot
        self.pose = None

    def update(self):
        self.pose = self.robot.pose()
        if self.pose is None:
            self.feedback_message = 'waiting for pose'
            return Status.RUNNING
        return Status.SUCCESS


class SetInitialPose(Behaviour):
    """Give the localisation the robot's pose until it reports one back."""

    def __init__(self, name, robot, pose):
        super().__init__(name)
        self.robot = robot
        self.pose = pose

    def update(self):
        if self.robot.pose() is not None:
            return Status.SUCCESS
        # Sent again every tick: AMCL ignores it until it is up.
        self.robot.set_initial_pose(self.pose)
        self.feedback_message = 'waiting for localisation'
        return Status.RUNNING


class Request(Behaviour):
    """Send a request once and wait for its answer: SUCCESS if it succeeded."""

    def __init__(self, name, send):
        super().__init__(name)
        self.send = send
        self.future = None

    def initialise(self):
        self.future = None

    def update(self):
        if self.future is None:
            self.future = self.send()
            if self.future is None:
                self.feedback_message = 'waiting for server'
                return Status.RUNNING
        if not self.future.done():
            self.feedback_message = 'waiting for answer'
            return Status.RUNNING
        return Status.SUCCESS if self.future.result() else Status.FAILURE


class WaitUntil(Behaviour):
    """RUNNING until condition() holds, then SUCCESS."""

    def __init__(self, name, condition):
        super().__init__(name)
        self.condition = condition

    def update(self):
        return Status.SUCCESS if self.condition() else Status.RUNNING


class Check(Behaviour):
    """SUCCESS if condition() holds, otherwise FAILURE."""

    def __init__(self, name, condition):
        super().__init__(name)
        self.condition = condition

    def update(self):
        return Status.SUCCESS if self.condition() else Status.FAILURE


class WaitForDetection(Behaviour):
    """RUNNING until the camera sees something; seen then holds its classes, best first."""

    def __init__(self, name, robot):
        super().__init__(name)
        self.robot = robot
        self.seen = []

    def initialise(self):
        self.since = self.robot.now()

    def update(self):
        seen = self.robot.seen_since(self.since)
        if not seen:
            self.feedback_message = 'show me the object'
            return Status.RUNNING
        self.seen = seen
        self.feedback_message = f'target: {seen[0]}'
        return Status.SUCCESS


class NextPosition(Behaviour):
    """Pick the first position not visited yet; RUNNING while there is none."""

    def __init__(self, name, robot):
        super().__init__(name)
        self.robot = robot
        self.visited = []
        self.pose = None

    def update(self):
        left = [pose for pose in self.robot.positions if pose not in self.visited]
        if not left:
            self.feedback_message = 'waiting for an object position (click it on the map)'
            return Status.RUNNING
        self.pose = left[0]
        self.visited.append(self.pose)
        self.feedback_message = f'going to {self.pose[0]:.2f}, {self.pose[1]:.2f}'
        return Status.SUCCESS


class LookAround(Behaviour):
    """
    Turn step by step until the camera sees something: SUCCESS, seen holds its classes.

    FAILURE after a full turn with nothing seen, or if a turn fails.
    """

    TURNS = 8  # steps of 45 degrees for a full turn; the camera sees about 70 degrees wide
    SETTLE = 0.5  # s after a turn before trusting the camera (motion blur)

    def __init__(self, name, robot):
        super().__init__(name)
        self.robot = robot
        self.seen = []

    def initialise(self):
        self.turns = 0
        self.future = None
        self.since = self.robot.now() + self.SETTLE
        self.seen = []

    def update(self):
        if self.future is not None:
            if not self.future.done():
                return Status.RUNNING
            if not self.future.result():
                self.feedback_message = 'turn failed'
                return Status.FAILURE
            self.future = None
            self.turns += 1
            self.since = self.robot.now() + self.SETTLE
        seen = self.robot.seen_since(self.since)
        if seen is None:
            self.feedback_message = 'waiting for the camera'
            return Status.RUNNING
        if seen:
            self.seen = seen
            self.feedback_message = f'saw {", ".join(seen)}'
            return Status.SUCCESS
        if self.turns == self.TURNS:
            self.feedback_message = 'nothing around'
            return Status.FAILURE
        self.future = self.robot.spin(2 * math.pi / self.TURNS)
        self.feedback_message = 'turning'
        return Status.RUNNING
