"""Map-building mission: explore, save the map, return to start."""

from dog.robot import Robot, run
from dog.trees.build_map import create_tree, MapConfig
import rclpy


def main(args=None):
    rclpy.init(args=args)
    robot = Robot('build_map')
    config = robot.read_config(MapConfig)
    run(robot, create_tree(robot, config), config.tick_period)


if __name__ == '__main__':
    main()
