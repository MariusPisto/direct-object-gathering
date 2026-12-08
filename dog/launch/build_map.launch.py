"""Bring up SLAM, Nav2, the frontier explorer and the map-building tree."""

import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def include(package, launch_file, **arguments):
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([FindPackageShare(package), 'launch', launch_file])),
        launch_arguments=arguments.items())


def generate_launch_description():
    use_sim_time = LaunchConfiguration('use_sim_time')
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),
        DeclareLaunchArgument('map_path', default_value=os.path.expanduser('~/map')),
        include('slam_toolbox', 'online_async_launch.py', use_sim_time=use_sim_time),
        include('nav2_bringup', 'navigation_launch.py', use_sim_time=use_sim_time),
        # Idle until the tree starts it through the control_exploration service.
        include('frontier_exploration_ros2', 'frontier_explorer.launch.py',
                use_sim_time=use_sim_time, autostart='false',
                control_service_enabled='true'),
        Node(
            package='dog', executable='build_map', output='screen',
            parameters=[{
                'use_sim_time': ParameterValue(use_sim_time, value_type=bool),
                'map_path': LaunchConfiguration('map_path'),
            }]),
    ])
