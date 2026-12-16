"""
The whole mission: navigation stack, then the dog node and its mission tree.

With a saved map: Nav2 + AMCL on it. Without one: SLAM, Nav2 and the frontier explorer
(build_map.launch.py without its tree), and the mission builds and saves the map first.
"""

import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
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


def navigation(context):
    use_sim_time = LaunchConfiguration('use_sim_time')
    map_file = os.path.expanduser(LaunchConfiguration('map_path').perform(context)) + '.yaml'
    if os.path.exists(map_file):
        return [include('nav2_bringup', 'bringup_launch.py',
                        map=map_file, use_sim_time=use_sim_time)]
    return [include('dog', 'build_map.launch.py', use_sim_time=use_sim_time, run_tree='false')]


def generate_launch_description():
    use_sim_time = ParameterValue(LaunchConfiguration('use_sim_time'), value_type=bool)
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),
        DeclareLaunchArgument(
            'map_path', default_value='~/DOG_RESSOURCES/map',
            description='Saved map, without extension: used if it exists, else built there'),
        OpaqueFunction(function=navigation),
        # its own node: the clicked positions survive a dog_node crash
        Node(package='dog', executable='positions', output='screen',
             parameters=[{'use_sim_time': use_sim_time}]),
        Node(
            package='dog', executable='dog_node', output='screen',
            parameters=[{
                'map_path': LaunchConfiguration('map_path'),
                'tick_period': 0.5,
                'use_sim_time': use_sim_time,
            }]),
    ])
