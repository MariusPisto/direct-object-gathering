"""Mission tree: explore the whole environment, save the map, return to start."""

from dog.behaviours.call_service import CallService
from dog.behaviours.convert import Convert
from frontier_exploration_ros2.srv import ControlExploration
from nav2_msgs.action import NavigateToPose
import py_trees
import py_trees_ros.action_clients
import py_trees_ros.subscribers
import py_trees_ros.transforms
import rclpy.qos
from slam_toolbox.srv import SaveMap
from std_msgs.msg import Empty, String

# frontier_explorer publishes this once, latched, when no frontier is left.
EXPLORATION_COMPLETE_QOS = rclpy.qos.QoSProfile(
    depth=1,
    reliability=rclpy.qos.ReliabilityPolicy.RELIABLE,
    durability=rclpy.qos.DurabilityPolicy.TRANSIENT_LOCAL,
)


def goal_at(transform):
    """Return a NavigateToPose goal at the pose of a map -> robot transform."""
    goal = NavigateToPose.Goal()
    goal.pose.header.frame_id = transform.header.frame_id
    goal.pose.pose.position.x = transform.transform.translation.x
    goal.pose.pose.position.y = transform.transform.translation.y
    goal.pose.pose.position.z = transform.transform.translation.z
    goal.pose.pose.orientation = transform.transform.rotation
    return goal


def create_root(map_path):
    """Build the tree that explores, saves the map to `map_path` and drives back to start."""
    root = py_trees.composites.Sequence('Build map', memory=True)
    root.add_children([
        py_trees_ros.transforms.ToBlackboard(
            name='Record start pose', variable_name='start_pose',
            target_frame='map', source_frame='base_footprint',
            qos_profile=rclpy.qos.QoSProfile(depth=100)),
        Convert('Start pose to goal', 'start_pose', 'start_goal', goal_at),
        CallService(
            'Start exploration', ControlExploration, '/control_exploration',
            ControlExploration.Request(action=ControlExploration.Request.ACTION_START),
            is_ok=lambda response: response.accepted),
        py_trees_ros.subscribers.WaitForData(
            name='Wait for exploration complete', topic_name='/exploration_complete',
            topic_type=Empty, qos_profile=EXPLORATION_COMPLETE_QOS),
        CallService(
            'Save map', SaveMap, '/slam_toolbox/save_map',
            SaveMap.Request(name=String(data=map_path)),
            is_ok=lambda response: response.result == SaveMap.Response.RESULT_SUCCESS),
        py_trees_ros.action_clients.FromBlackboard(
            name='Return to start', action_type=NavigateToPose,
            action_name='navigate_to_pose', key='start_goal'),
    ])
    return root
