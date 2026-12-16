"""Bring up SLAM, Nav2, the frontier explorer and the map-building tree."""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.conditions import IfCondition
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
    use_sim_time = ParameterValue(LaunchConfiguration('use_sim_time'), value_type=bool)
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),
        DeclareLaunchArgument('run_tree', default_value='true',
                              description='Start the build_map tree (mission.launch.py does not)'),
        include('slam_toolbox', 'online_async_launch.py',
                use_sim_time=LaunchConfiguration('use_sim_time')),
        include('nav2_bringup', 'navigation_launch.py',
                use_sim_time=LaunchConfiguration('use_sim_time')),
        Node(
            package='frontier_exploration_ros2', executable='frontier_explorer',
            name='frontier_explorer', output='screen',
            parameters=[
                PathJoinSubstitution(
                    [FindPackageShare('frontier_exploration_ros2'), 'config', 'params.yaml']),
                # What the build_map tree relies on; set here so a different
                # params.yaml cannot silently break it.
                {
                    'use_sim_time': use_sim_time,
                    'autostart': False,  # the tree starts it via /control_exploration
                    'control_service_enabled': True,
                    'completion_event_enabled': True,  # the tree waits on /exploration_complete
                    'completion_event_topic': 'exploration_complete',
                    'return_to_start_on_complete': False,
                    'map_qos_durability': 'transient_local',
                },
            ]),
        Node(
            package='dog', executable='build_map', output='screen',
            condition=IfCondition(LaunchConfiguration('run_tree')),
            parameters=[
                PathJoinSubstitution([FindPackageShare('dog'), 'config', 'build_map.yaml']),
                {'use_sim_time': use_sim_time},
            ]),
    ])
