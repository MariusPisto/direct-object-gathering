"""Patrol mission: load the map, visit every position of positions.yaml, return to start."""

from dog.robot import Robot, run
from dog.trees.patrol import create_patrol_tree, PatrolConfig
import rclpy


def main(args=None):
    rclpy.init(args=args)
    robot = Robot('patrol')
    config = robot.read_config(PatrolConfig)
    run(robot, create_patrol_tree(robot, config), config.tick_period)


if __name__ == '__main__':
    main()
