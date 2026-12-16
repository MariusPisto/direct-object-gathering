"""
turtlebot3_world with the camera robot (OAK-D Pro) from gerald-rocher/Turtlebot3.

Pictures of a mouse, a remote and a bottle hang on the obstacles in front of the robot;
start.jpg (the object to find, shown to the robot) waits outside the arena. Drag any of
them in Gazebo to place them.
The detect node plays the OAK camera: it publishes only the detections, on /detections.
"""
import math
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (AppendEnvironmentVariable, DeclareLaunchArgument,
                            IncludeLaunchDescription, SetEnvironmentVariable, TimerAction)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

START = (-2.0, -0.5)  # where the robot spawns


def include(package, path, **arguments):
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory(package), 'launch', path)),
        launch_arguments=arguments.items())


def picture(name, x, y, facing=None):
    """
    Spawn a 30 x 40 cm photo on the obstacle at (x, y), facing yaw facing (radians).

    By default it faces the robot's start.
    """
    if facing is None:
        facing = math.atan2(START[1] - y, START[0] - x)
    texture = os.path.join(get_package_share_directory('dog'), 'pictures', name + '.jpg')
    box = '<geometry><box><size>0.01 0.3 0.4</size></box></geometry>'
    sdf = (f'<sdf version="1.6"><model name="{name}"><static>true</static><link name="link">'
           f'<collision name="collision">{box}</collision><visual name="visual">{box}'
           f'<material><ambient>1 1 1 1</ambient><diffuse>1 1 1 1</diffuse>'
           f'<pbr><metal><albedo_map>{texture}</albedo_map></metal></pbr></material>'
           f'</visual></link></model></sdf>')
    # the photo is on the box's -x face, so the box turns away from the start;
    # 0.16 m out from the centre clears the obstacle (radius 0.15)
    return Node(package='ros_gz_sim', executable='create', output='screen',
                arguments=['-name', name, '-string', sdf,
                           '-x', str(x + 0.16 * math.cos(facing)),
                           '-y', str(y + 0.16 * math.sin(facing)), '-z', '0.21',
                           '-Y', str(facing + math.pi)])


def generate_launch_description():
    gazebo = get_package_share_directory('turtlebot3_gazebo')
    world = os.path.join(gazebo, 'worlds', 'turtlebot3_world.world')
    gui = IfCondition(LaunchConfiguration('gui'))
    return LaunchDescription([
        DeclareLaunchArgument('gui', default_value='true',
                              description='Open the Gazebo window and RViz'),
        AppendEnvironmentVariable('GZ_SIM_RESOURCE_PATH', os.path.join(gazebo, 'models')),
        SetEnvironmentVariable('PROJECT_MODEL', 'turtlebot3_burger_oak_d_pro'),
        include('ros_gz_sim', 'gz_sim.launch.py', gz_args=f'-r -s -v4 {world}'),
        # GUI started after the server: avoids the Fortress "sun already exists" crash
        TimerAction(period=5.0, condition=gui, actions=[
            include('ros_gz_sim', 'gz_sim.launch.py', gz_args='-g -v4 '),
        ]),
        include('turtlebot3_gazebo', 'projects/projects_robot_state_publisher.launch.py',
                use_sim_time='true'),
        include('turtlebot3_gazebo', 'projects/projects_spawn_turtlebot3_bucket.launch.py',
                x_pose=str(START[0]), y_pose=str(START[1])),
        picture('mouse', -1.1, 0.0),
        picture('remote', -1.1, -1.1),
        picture('bottle', -1.1, 1.1),
        # outside the arena, facing -x: dragged in front of the robot, it faces the camera
        picture('start', 3.5, -0.5, facing=math.pi),
        Node(package='dog', executable='detect', output='screen',
             parameters=[{'use_sim_time': True}]),
        Node(package='rviz2', executable='rviz2', name='rviz2', output='screen', condition=gui,
             parameters=[{'use_sim_time': True}],
             arguments=['-d', os.path.join(gazebo, 'rviz', 'tb3_gazebo.rviz')]),
    ])
