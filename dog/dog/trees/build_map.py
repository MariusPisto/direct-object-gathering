"""Mission tree: explore the whole environment, then save the map."""

from dog.behaviours.call_service import CallService
from frontier_exploration_ros2.srv import ControlExploration
import py_trees
import py_trees_ros.subscribers
import rclpy.qos
from slam_toolbox.srv import SaveMap
from std_msgs.msg import Empty, String

# frontier_explorer publishes this once, latched, when no frontier is left.
EXPLORATION_COMPLETE_QOS = rclpy.qos.QoSProfile(
    depth=1,
    reliability=rclpy.qos.ReliabilityPolicy.RELIABLE,
    durability=rclpy.qos.DurabilityPolicy.TRANSIENT_LOCAL,
)


def create_root(map_path):
    """Build the tree that explores until no frontier is left, then saves to `map_path`."""
    root = py_trees.composites.Sequence('Build map', memory=True)
    root.add_children([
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
    ])
    return root
