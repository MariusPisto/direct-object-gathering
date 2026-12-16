"""Run the mission trees against a fake robot."""

from dog.behaviours import LookAround, toggle_position
from dog.trees.build_map import create_tree, MapConfig
from dog.trees.dance import create_dance, DANCE_MOVES
from dog.trees.mission import create_mission
from dog.trees.patrol import create_patrol_tree, PatrolConfig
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


class PatrolRobot(FakeRobot):

    def __init__(self, reaches_goal=True):
        super().__init__(reaches_goal)
        self.localised = False

    def pose(self):
        return (0.0, 0.0, 0.0) if self.localised else None

    def set_initial_pose(self, pose):
        self.calls.append(('initial_pose', pose))

    def navigation_active(self):
        return self.servers_up


def make_patrol_tree(robot, tmp_path):
    (tmp_path / 'positions.yaml').write_text(
        'start: {x: 0.5, y: 0.0}\n'
        'positions:\n'
        '  - {x: 1.0, y: 2.0, yaw: 0.5}\n'
        '  - {x: -1.0, y: 0.0}\n')
    return create_patrol_tree(robot, PatrolConfig(resources_dir=str(tmp_path), tick_period=0.1))


def test_patrol_visits_every_position_then_returns_to_start(tmp_path):
    robot = PatrolRobot()
    root = make_patrol_tree(robot, tmp_path)
    root.tick_once()
    assert root.status == Status.RUNNING  # AMCL not localised yet
    assert robot.calls == [('initial_pose', (0.5, 0.0, 0.0))]
    robot.localised = True
    root.tick_once()
    assert root.status == Status.RUNNING  # Nav2 not active yet
    assert len(robot.calls) == 1
    robot.servers_up = True
    root.tick_once()
    assert root.status == Status.SUCCESS
    assert robot.calls[1:] == [
        ('go_to', (1.0, 2.0, 0.5)), ('go_to', (-1.0, 0.0, 0.0)), ('go_to', (0.5, 0.0, 0.0))]


def test_patrol_stops_when_a_position_is_not_reached(tmp_path):
    robot = PatrolRobot(reaches_goal=False)
    robot.localised = True
    robot.servers_up = True
    root = make_patrol_tree(robot, tmp_path)
    root.tick_once()
    assert root.status == Status.FAILURE
    assert robot.calls == [('go_to', (1.0, 2.0, 0.5))]


class MissionRobot(PatrolRobot):
    """At start; the camera sees `shown`, then what `views` says for each position reached."""

    def __init__(self, positions, views, reaches_goal=True):
        super().__init__(reaches_goal)
        self.localised = self.servers_up = True
        self.positions = positions
        self.views = views
        self.seen = None

    def go_to(self, pose):
        self.seen = self.views.get(pose, [])
        return super().go_to(pose)

    def now(self):
        return 0.0

    def seen_since(self, since):
        return self.seen


def make_mission(robot, tmp_path):
    (tmp_path / 'map.yaml').write_text('saved')
    return create_mission(robot, MapConfig(map_path=str(tmp_path / 'map'), tick_period=0.1))


def test_mission_visits_positions_until_it_sees_the_target(tmp_path):
    robot = MissionRobot([(1.0, 0.0, 0.0), (2.0, 0.0, 0.0)],
                         {(1.0, 0.0, 0.0): ['remote'], (2.0, 0.0, 0.0): ['bottle', 'pen']})
    root = make_mission(robot, tmp_path)
    root.tick_once()
    assert root.status == Status.RUNNING
    assert root.tip().feedback_message == 'show me the object'
    robot.seen = ['bottle']
    root.tick_once()
    assert root.status == Status.RUNNING  # remote at the first position: try the next
    root.tick_once()
    assert root.status == Status.SUCCESS
    assert robot.calls == [
        ('go_to', (1.0, 0.0, 0.0)), ('go_to', (2.0, 0.0, 0.0)),
        *[('spin', angle) for angle in DANCE_MOVES], ('go_to', (0.0, 0.0, 0.0))]


def test_mission_waits_for_positions(tmp_path):
    robot = MissionRobot([], {(1.0, 0.0, 0.0): ['bottle']})
    robot.seen = ['bottle']
    root = make_mission(robot, tmp_path)
    root.tick_once()
    assert root.status == Status.RUNNING
    assert root.tip().name == 'Next position'
    robot.positions.append((1.0, 0.0, 0.0))
    root.tick_once()
    assert root.status == Status.SUCCESS


def test_mission_builds_the_map_when_none_is_saved(tmp_path):
    robot = MissionRobot([], {})
    root = create_mission(robot, MapConfig(map_path=str(tmp_path / 'map'), tick_period=0.1))
    root.tick_once()
    assert robot.calls == ['start']


def test_mission_builds_without_robot():
    assert create_mission(None, None).name == 'Mission'  # what py-trees-render does


def test_look_around_fails_after_a_full_turn():
    robot = MissionRobot([], {})
    robot.seen = []
    look = LookAround('Look around', robot)
    for _ in range(LookAround.TURNS):
        look.tick_once()
        assert look.status == Status.RUNNING
    look.tick_once()
    assert look.status == Status.FAILURE
    assert len(robot.calls) == LookAround.TURNS


def test_click_adds_a_position_and_a_click_on_it_removes_it():
    positions = []
    toggle_position(positions, 1.0, 2.0)
    toggle_position(positions, 3.0, 0.0)
    assert positions == [(1.0, 2.0, 0.0), (3.0, 0.0, 0.0)]
    toggle_position(positions, 1.1, 2.1)
    assert positions == [(3.0, 0.0, 0.0)]
