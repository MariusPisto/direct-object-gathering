"""ROS side shared by every mission: the Robot node and the tree runner."""

from dataclasses import fields
import math
import os

from action_msgs.msg import GoalStatus
from frontier_exploration_ros2.srv import ControlExploration
from geometry_msgs.msg import Pose, PoseArray, PoseWithCovarianceStamped
from nav2_msgs.action import NavigateToPose, Spin
import py_trees
import py_trees_ros
import rclpy
from rclpy.action import ActionClient
from rclpy.node import Node
from rclpy.parameter import Parameter
from rclpy.qos import DurabilityPolicy, QoSProfile
from rclpy.task import Future
from rclpy.time import Time
from slam_toolbox.srv import SaveMap
from std_msgs.msg import Empty, String
from std_srvs.srv import Trigger
from tf2_ros import TransformException
from tf2_ros.buffer import Buffer
from tf2_ros.transform_listener import TransformListener
from vision_msgs.msg import Detection2DArray

PARAMETER_TYPES = {str: Parameter.Type.STRING, float: Parameter.Type.DOUBLE}
# frontier_explorer publishes the completion event once, latched.
LATCHED = QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL)


class Robot(Node):
    """Everything the missions need from ROS, behind plain methods."""

    def __init__(self, name):
        super().__init__(name)
        self.exploration_complete = False
        self.exploration = self.create_client(ControlExploration, '/control_exploration')
        self.slam = self.create_client(SaveMap, '/slam_toolbox/save_map')
        self.navigator = ActionClient(self, NavigateToPose, 'navigate_to_pose')
        self.spinner = ActionClient(self, Spin, 'spin')
        self.initial_pose = self.create_publisher(PoseWithCovarianceStamped, '/initialpose', 1)
        self.navigation_state = self.create_client(
            Trigger, '/lifecycle_manager_navigation/is_active')
        self.navigation_query = None
        self.navigation_ready = False
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.create_subscription(
            Empty, '/exploration_complete', self.exploration_complete_callback, LATCHED)
        self.positions = []  # from the positions node
        self.create_subscription(PoseArray, '/object_positions', self.positions_callback, LATCHED)
        self.detections = None  # (time received, classes best first)
        self.create_subscription(Detection2DArray, '/detections', self.detections_callback, 10)

    def exploration_complete_callback(self, msg):
        self.exploration_complete = True

    def positions_callback(self, msg):
        self.positions = [(pose.position.x, pose.position.y, 0.0) for pose in msg.poses]

    def detections_callback(self, msg):
        results = sorted(((result.hypothesis.score, result.hypothesis.class_id)
                          for detection in msg.detections for result in detection.results),
                         reverse=True)
        self.detections = (self.now(), [name for _, name in results])

    def now(self):
        return self.get_clock().now().nanoseconds / 1e9

    def seen_since(self, since):
        """Classes of the last camera message if received after since, else None."""
        if self.detections is None or self.detections[0] <= since:
            return None
        return self.detections[1]

    def pose(self):
        """Return (x, y, yaw) in the map frame, or None until SLAM or AMCL localises the robot."""
        try:
            transform = self.tf_buffer.lookup_transform('map', 'base_footprint', Time())
        except TransformException:
            return None
        t, q = transform.transform.translation, transform.transform.rotation
        yaw = math.atan2(2.0 * (q.w * q.z + q.x * q.y), 1.0 - 2.0 * (q.y * q.y + q.z * q.z))
        return (t.x, t.y, yaw)

    def start_exploration(self):
        request = ControlExploration.Request(action=ControlExploration.Request.ACTION_START)
        return self.call(self.exploration, request, lambda response: response.accepted)

    def save_map(self, path):
        path = os.path.expanduser(path)
        # slam_toolbox does not create missing folders
        os.makedirs(os.path.dirname(path), exist_ok=True)
        request = SaveMap.Request(name=String(data=path))
        return self.call(
            self.slam, request,
            lambda response: response.result == SaveMap.Response.RESULT_SUCCESS)

    def navigation_active(self):
        """Return True once Nav2 reports all its servers active (earlier goals are rejected)."""
        query = self.navigation_query
        if self.navigation_ready or not self.navigation_state.service_is_ready():
            return self.navigation_ready
        if query is not None and query.done():
            self.navigation_ready = query.result() is not None and query.result().success
            query = None
        if query is None and not self.navigation_ready:
            query = self.navigation_state.call_async(Trigger.Request())
        self.navigation_query = query
        return self.navigation_ready

    def set_initial_pose(self, pose):
        """Tell AMCL the robot is at (x, y, yaw) in the map frame."""
        msg = PoseWithCovarianceStamped()
        msg.header.frame_id = 'map'
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.pose.pose = to_pose(pose)
        # AMCL's default initial spread: 0.5 m on x and y, 15 degrees on yaw
        msg.pose.covariance[0] = msg.pose.covariance[7] = 0.25
        msg.pose.covariance[35] = 0.0685
        self.initial_pose.publish(msg)

    def go_to(self, pose):
        """Send Nav2 to (x, y, yaw); the future resolves to True once it is reached."""
        goal = NavigateToPose.Goal()
        goal.pose.header.frame_id = 'map'
        goal.pose.pose = to_pose(pose)
        return self.send_goal(self.navigator, goal)

    def spin(self, angle):
        """Turn in place by angle radians (positive is left) with Nav2's spin behaviour."""
        goal = Spin.Goal(target_yaw=angle)
        goal.time_allowance.sec = 10
        return self.send_goal(self.spinner, goal)

    @staticmethod
    def send_goal(client, goal):
        """Send an action goal; the future resolves to True on success. None if not ready."""
        if not client.server_is_ready():
            return None
        done = Future()

        def on_goal_response(future):
            handle = future.result()
            if not handle.accepted:
                done.set_result(False)
                return
            handle.get_result_async().add_done_callback(
                lambda result: done.set_result(
                    result.result().status == GoalStatus.STATUS_SUCCEEDED))

        client.send_goal_async(goal).add_done_callback(on_goal_response)
        return done

    @staticmethod
    def call(client, request, is_ok):
        """Call a service; the future resolves to is_ok(response). None if not available yet."""
        if not client.service_is_ready():
            return None
        done = Future()
        client.call_async(request).add_done_callback(
            lambda future: done.set_result(
                future.result() is not None and is_ok(future.result())))
        return done

    def read_config(self, config_class):
        """Fill a config dataclass from ROS parameters of the same names."""
        return config_class(**{
            field.name: self.declare_parameter(field.name, PARAMETER_TYPES[field.type]).value
            for field in fields(config_class)})


def to_pose(pose):
    """(x, y, yaw) to a geometry_msgs Pose."""
    x, y, yaw = pose
    msg = Pose()
    msg.position.x = x
    msg.position.y = y
    msg.orientation.z = math.sin(yaw / 2.0)
    msg.orientation.w = math.cos(yaw / 2.0)
    return msg


def run(robot, root, tick_period):
    """Tick the tree on the robot node until it succeeds or fails, then shut ROS down."""
    tree = py_trees_ros.trees.BehaviourTree(root)
    tree.setup(node=robot, timeout=15.0)
    finished = Future()
    status = robot.create_publisher(String, '/robot_status', LATCHED)
    last = None

    def stop_when_finished(tree):
        nonlocal last
        if tree.root.status != py_trees.common.Status.RUNNING:
            text = f'{tree.root.name}: {tree.root.status.value}'
            finished.set_result(tree.root.status)
        else:
            tip = tree.root.tip()
            text = f'{tip.name}: {tip.feedback_message}' if tip.feedback_message else tip.name
        if text != last:
            status.publish(String(data=text))
            last = text

    tree.tick_tock(period_ms=1000.0 * tick_period, post_tick_handler=stop_when_finished)
    try:
        rclpy.spin_until_future_complete(robot, finished)
        robot.get_logger().info(f'{root.name} finished: {finished.result()}')
    except KeyboardInterrupt:
        pass
    finally:
        tree.shutdown()
        rclpy.try_shutdown()
