"""Dance mission: wiggle and turn in place (needs Nav2 running)."""

from dog.robot import Robot, run
from dog.trees.dance import create_dance
import rclpy


def main(args=None):
    rclpy.init(args=args)
    robot = Robot('dance')
    run(robot, create_dance(robot), tick_period=0.5)


if __name__ == '__main__':
    main()
