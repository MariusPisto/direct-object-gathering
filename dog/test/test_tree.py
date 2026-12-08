"""Run the map-building tree against a fake robot."""

from dog.tree import create_dance, create_tree, DANCE_MOVES, MapConfig
from py_trees.common import Status


class Answer:
    """An already-answered request."""

    def __init__(self, ok):
        self.ok = ok

    def done(self):
        return True

    def result(self):
        return self.ok


class FakeRobot:

    def __init__(self, reaches_goal=True):
        self.exploration_complete = False
        self.servers_up = False
        self.reaches_goal = reaches_goal
        self.calls = []

    def pose(self):
        return (1.0, 2.0, 0.5)

    def start_exploration(self):
        if not self.servers_up:
            return None
        self.calls.append('start')
        return Answer(True)

    def save_map(self, path):
        self.calls.append(('save', path))
        return Answer(True)

    def go_to(self, pose):
        self.calls.append(('go_to', pose))
        return Answer(self.reaches_goal)

    def spin(self, angle):
        self.calls.append(('spin', angle))
        return Answer(self.reaches_goal)


def make_tree(robot):
    return create_tree(robot, MapConfig(map_path='~/map', tick_period=0.1))


def test_explores_saves_and_returns_to_start():
    robot = FakeRobot()
    root = make_tree(robot)
    root.tick_once()
    assert root.status == Status.RUNNING  # explorer service not up yet
    robot.servers_up = True
    root.tick_once()
    assert root.status == Status.RUNNING  # exploring
    assert robot.calls == ['start']
    robot.exploration_complete = True
    root.tick_once()
    assert root.status == Status.SUCCESS
    assert robot.calls == ['start', ('save', '~/map'), ('go_to', (1.0, 2.0, 0.5))]


def test_fails_when_start_is_not_reached():
    robot = FakeRobot(reaches_goal=False)
    robot.servers_up = True
    robot.exploration_complete = True
    root = make_tree(robot)
    root.tick_once()
    assert root.status == Status.FAILURE


def test_builds_without_robot():
    assert make_tree(None).name == 'Build map'  # what py-trees-render does


def test_dance_spins_through_every_move():
    robot = FakeRobot()
    root = create_dance(robot)
    root.tick_once()
    assert root.status == Status.SUCCESS
    assert robot.calls == [('spin', angle) for angle in DANCE_MOVES]


def test_dance_stops_when_a_spin_fails():
    robot = FakeRobot(reaches_goal=False)
    root = create_dance(robot)
    root.tick_once()
    assert root.status == Status.FAILURE
    assert robot.calls == [('spin', DANCE_MOVES[0])]
