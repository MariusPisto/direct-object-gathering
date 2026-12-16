"""The whole mission: map, learn the shown object, find it at the clicked positions, dance."""

from dog.robot import Robot, run
from dog.trees.build_map import MapConfig
from dog.trees.mission import create_mission
import rclpy


def main(args=None):
    rclpy.init(args=args)
    robot = Robot('dog')
    config = robot.read_config(MapConfig)
    run(robot, create_mission(robot, config), config.tick_period)


if __name__ == '__main__':
    main()
