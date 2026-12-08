"""Leaf behaviours of the missions (no ROS dependency).

They only use the robot object, which provides pose(), exploration_complete,
start_exploration(), save_map(path), go_to(pose), spin(angle),
set_initial_pose(pose) and navigation_active(). Requests return None
while their server is not available, otherwise a future whose result() is
True on success.
"""

from py_trees.behaviour import Behaviour
from py_trees.common import Status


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
