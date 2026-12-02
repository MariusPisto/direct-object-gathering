"""Minimal py_trees draft (no ROS) of the robot behaviour, highest priority first:

    1. Obstacle close            -> Evitement (safety first, also while going home)
    2. Needs charge              -> GoHome, then Recharge (stays until the battery is full)
    3. Acquisition (once)        -> ExploreMap, then GoHome + Recharge
    4. Search (not found, destinations left)
                                 -> ComputePath (replanned every tick), FollowPath, Inference,
                                    then Dance if it is the right object, else NextDestination
    5. Mission over              -> GoHome

Run inside the ros2 distrobox:  python3 py_trees_draft.py
"""
import py_trees
from py_trees.common import Access, Status

EPSILON = 0.2         # battery level (0..1) under which the robot goes home
BATTERY_FULL = 0.95   # recharge ends above this level
DISTANCE_MIN = 0.4    # m, obstacle distance that triggers avoidance
GOAL_TOLERANCE = 0.1  # m, destination reached under this distance
DESTINATIONS = ['A', 'B', 'C']  # candidate object positions, visited in order

# Fake readings, one per tick:
# (battery, obstacle distance, map coverage, at base, distance to goal, inference says right object).
FAKE_DATA = [
    (1.0, 1.0, 0.3, False, 5.0, False),   # exploring
    (0.9, 0.3, 0.6, False, 5.0, False),   # obstacle -> Evitement
    (0.8, 1.0, 1.0, False, 5.0, False),   # map done -> GoHome
    (0.7, 1.0, 1.0, True, 5.0, False),    # at base -> Recharge
    (1.0, 1.0, 1.0, True, 5.0, False),    # charged -> acquisition done
    (1.0, 1.0, 1.0, False, 0.05, False),  # destination A reached, wrong object -> NextDestination
    (0.1, 1.0, 1.0, False, 2.0, False),   # battery low -> GoHome
    (0.1, 0.3, 1.0, False, 2.0, False),   # obstacle while going home -> Evitement wins
    (0.5, 1.0, 1.0, True, 2.0, False),    # above EPSILON but not full -> keeps recharging
    (1.0, 1.0, 1.0, True, 2.0, False),    # full -> back to destination B
    (0.9, 1.0, 1.0, False, 0.05, True),   # destination B reached, right object -> Dance
    (0.9, 1.0, 1.0, False, 2.0, True),    # found -> GoHome
]
KEYS = ('battery', 'distance', 'coverage', 'at_base', 'goal_distance', 'is_target')


class NeedsCharge(py_trees.behaviour.Behaviour):
    """Condition with hysteresis: turns on under EPSILON and only turns off once the battery is full."""

    def __init__(self):
        super().__init__('NeedsCharge')
        self.bb = self.attach_blackboard_client(name=self.name)
        self.bb.register_key('battery', access=Access.READ)
        self.charging = False

    def update(self):
        if self.bb.battery < EPSILON:
            self.charging = True
        elif self.bb.battery >= BATTERY_FULL:
            self.charging = False
        self.feedback_message = f'battery = {self.bb.battery}'
        return Status.SUCCESS if self.charging else Status.FAILURE


class Check(py_trees.behaviour.Behaviour):
    """Condition leaf: SUCCESS if test(blackboard value) is true, FAILURE otherwise."""

    def __init__(self, name, key, test):
        super().__init__(name)
        self.key, self.test = key, test
        self.bb = self.attach_blackboard_client(name=name)
        self.bb.register_key(key, access=Access.READ)

    def update(self):
        value = self.bb.get(self.key)
        self.feedback_message = f'{self.key} = {value}'
        return Status.SUCCESS if self.test(value) else Status.FAILURE


class Do(py_trees.behaviour.Behaviour):
    """Action leaf: RUNNING until done(blackboard value) is true, or SUCCESS at once without a key.

    In ROS this would publish a Twist on /cmd_vel, or send a Nav2 goal for GoHome / FollowPath.
    """

    def __init__(self, name, key=None, done=None):
        super().__init__(name)
        self.key, self.done = key, done
        self.bb = self.attach_blackboard_client(name=name)
        if key:
            self.bb.register_key(key, access=Access.READ)

    def update(self):
        print(f'    -> {self.name}')
        if self.key is None or self.done(self.bb.get(self.key)):
            return Status.SUCCESS
        return Status.RUNNING


class NextDestination(py_trees.behaviour.Behaviour):
    """Moves to the next candidate position; ComputePath plans to it on the next tick."""

    def __init__(self):
        super().__init__('NextDestination')
        self.bb = self.attach_blackboard_client(name=self.name)
        self.bb.register_key('goal_index', access=Access.WRITE)

    def update(self):
        self.bb.goal_index += 1
        print(f'    -> {self.name} ({DESTINATIONS[self.bb.goal_index] if self.bb.goal_index < len(DESTINATIONS) else "none left"})')
        return Status.SUCCESS


def branch(name, *children):
    # Sequence: each child runs only if the previous one succeeded (conditions first, then actions).
    return py_trees.composites.Sequence(name, memory=False, children=list(children))


def go_home_and_recharge(name):
    # memory=True: once at base, stay on Recharge instead of re-checking GoHome every tick.
    return py_trees.composites.Sequence(name, memory=True, children=[
        Do('GoHome', 'at_base', bool),
        Do('Recharge', 'battery', lambda b: b >= BATTERY_FULL),
    ])


def create_root():
    # memory=True: resume at the running step instead of restarting at ExploreMap every tick.
    # A higher-priority branch (obstacle, battery) still interrupts it and restarts it from the top.
    acquisition = py_trees.composites.Sequence('ExploreThenRecharge', memory=True, children=[
        Do('ExploreMap', 'coverage', lambda c: c >= 1.0),
        go_home_and_recharge('HomeAfterExplore'),
        py_trees.behaviours.SetBlackboardVariable(
            'MarkAcquired', variable_name='acquisition_done', variable_value=True, overwrite=True),
    ])
    # At the destination: dance if it is the right object, otherwise switch to the next destination.
    check_object = py_trees.composites.Selector('CheckObject', memory=False, children=[
        branch('RightObject',
               Check('IsTarget', 'is_target', bool),
               Do('Dance'),  # shortcut: one tick; a real dance returns RUNNING until the move ends
               py_trees.behaviours.SetBlackboardVariable(
                   'MarkFound', variable_name='found', variable_value=True, overwrite=True)),
        NextDestination(),
    ])
    # memory=False: ComputePath runs again every tick, so the path follows map changes (dynamic).
    navigation = branch('Navigation',
                        Do('ComputePath'),
                        Do('FollowPath', 'goal_distance', lambda d: d < GOAL_TOLERANCE),
                        Do('Inference'),  # in ROS: run the model on the camera image, write 'is_target'
                        check_object)
    # Selector: tries branches left to right, the first one that does not fail wins (= priority).
    return py_trees.composites.Selector('Priorities', memory=False, children=[
        branch('Evitement', Check('ObstacleClose', 'distance', lambda d: d < DISTANCE_MIN),
               Do('AvoidObstacle')),
        branch('Battery', NeedsCharge(), go_home_and_recharge('HomeToRecharge')),
        branch('Acquisition', Check('NotAcquired', 'acquisition_done', lambda done: not done),
               acquisition),
        branch('Search',
               Check('NotFound', 'found', lambda found: not found),
               Check('DestinationsLeft', 'goal_index', lambda i: i < len(DESTINATIONS)),
               navigation),
        Do('MissionOver: GoHome', 'at_base', bool),
    ])


def init_blackboard():
    for key, value in {'acquisition_done': False, 'found': False, 'goal_index': 0}.items():
        py_trees.blackboard.Blackboard.set(f'/{key}', value)


def main():
    init_blackboard()
    tree = py_trees.trees.BehaviourTree(create_root())
    tree.setup()
    for i, readings in enumerate(FAKE_DATA):
        print(f'--- tick {i} ---')
        # Fake sensors: in ROS, py_trees_ros.subscribers.ToBlackboard nodes write these keys.
        for key, value in zip(KEYS, readings):
            py_trees.blackboard.Blackboard.set(f'/{key}', value)
        tree.tick()
        print(py_trees.display.unicode_tree(tree.root, show_status=True))


if __name__ == '__main__':
    main()
