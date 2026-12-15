"""turtlebot3_world with the camera robot (OAK-D Pro) from gerald-rocher/Turtlebot3."""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (AppendEnvironmentVariable, DeclareLaunchArgument,
                            IncludeLaunchDescription, SetEnvironmentVariable, TimerAction)
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def include(package, path, **arguments):
    return IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory(package), 'launch', path)),
        launch_arguments=arguments.items())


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
                x_pose='-2.0', y_pose='-0.5'),
        Node(package='rviz2', executable='rviz2', name='rviz2', output='screen', condition=gui,
             parameters=[{'use_sim_time': True}],
             arguments=['-d', os.path.join(gazebo, 'rviz', 'tb3_gazebo.rviz')]),
    ])
