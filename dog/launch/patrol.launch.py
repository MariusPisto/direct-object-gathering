"""Bring up Nav2 with AMCL on the saved map, then the patrol tree."""

import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    use_sim_time = ParameterValue(LaunchConfiguration('use_sim_time'), value_type=bool)
    resources_dir = LaunchConfiguration('resources_dir')
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),
        DeclareLaunchArgument(
            'resources_dir', default_value=os.path.expanduser('~/DOG_RESSOURCES'),
            description='Folder with map.yaml, map.pgm and positions.yaml'),
        # map_server + AMCL + navigation
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                PathJoinSubstitution(
                    [FindPackageShare('nav2_bringup'), 'launch', 'bringup_launch.py'])),
            launch_arguments={
                'map': PathJoinSubstitution([resources_dir, 'map.yaml']),
                'use_sim_time': LaunchConfiguration('use_sim_time'),
            }.items()),
        Node(
            package='dog', executable='patrol', output='screen',
            parameters=[{
                'resources_dir': resources_dir,
                'tick_period': 0.5,
                'use_sim_time': use_sim_time,
            }]),
    ])
