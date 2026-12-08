"""Run the map-building tree until it succeeds or fails."""

import os

from dog.trees.build_map import create_root
import py_trees
import py_trees_ros.trees
import rclpy
from rclpy.task import Future


def main():
    rclpy.init()
    node = rclpy.create_node('build_map')
    map_path = node.declare_parameter('map_path', os.path.expanduser('~/map')).value
    tree = py_trees_ros.trees.BehaviourTree(create_root(map_path))
    tree.setup(node=node)  # waits for Nav2's navigate_to_pose server, however long it takes
    finished = Future()

    def stop_when_finished(tree):
        if tree.root.status != py_trees.common.Status.RUNNING:
            finished.set_result(tree.root.status)

    tree.tick_tock(period_ms=500.0, post_tick_handler=stop_when_finished)
    try:
        rclpy.spin_until_future_complete(node, finished)
        node.get_logger().info(f'Map building finished: {finished.result()}')
    except KeyboardInterrupt:
        pass
    finally:
        tree.shutdown()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
