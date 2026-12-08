# direct-object-gathering

ROS 2 project for a TurtleBot3 Burger. Our code lives in the `dog` package.

## Requirements

- Ubuntu 22.04 with ROS 2 Humble installed
- `rosdep` initialized once: `sudo rosdep init`
- In `~/.bashrc`:
  ```bash
  source /opt/ros/humble/setup.bash
  source ~/ros2_turtle/install/setup.bash
  export TURTLEBOT3_MODEL=burger
  export RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
  ```

## Install

```bash
mkdir -p ~/ros2_turtle/src && cd ~/ros2_turtle/src
git clone https://github.com/MariusPisto/direct-object-gathering.git
cd direct-object-gathering
make install
source ~/ros2_turtle/install/setup.bash
```

`make install` clones the dependencies listed in `deps.repos` next to this repo, installs their system packages and builds the workspace. After editing the code, run `make build`.

## Start

Use one terminal per command.

1. Simulation:
   ```bash
   ros2 launch turtlebot3_gazebo turtlebot3_world.launch.py
   ```
2. Foxglove bridge (optional, then connect Foxglove to `ws://localhost:8765`):
   ```bash
   ros2 launch foxglove_bridge foxglove_bridge_launch.xml
   ```
3. SLAM (builds the map from the lidar on `/map`; drop `use_sim_time:=True` on the real robot):
   ```bash
   ros2 launch slam_toolbox online_async_launch.py use_sim_time:=True
   ```
   Drive around with `ros2 run turtlebot3_teleop teleop_keyboard`, then save the map:
   ```bash
   ros2 run nav2_map_server map_saver_cli -f ~/map
   ```
4. Full map, built automatically (replaces step 3: do not run both). Starts SLAM, Nav2 and the frontier explorer, then the `build_map` behavior tree explores until no frontier is left, saves the map to `~/map` and drives back to where it started (pass `use_sim_time:=false` on the real robot):
   ```bash
   ros2 launch dog build_map.launch.py use_sim_time:=true map_path:=$HOME/map
   ```
   Watch the tree live with `py-trees-tree-watcher`. In `turtlebot3_world` the lidar sees the whole arena from the start, so the robot has nothing to explore and stays put; start the simulation with `turtlebot3_house.launch.py` to see it explore.

   Render the tree as an image (writes `build_map.dot`, `.png` and `.svg` in the current folder; `-b` also draws the blackboard keys):
   ```bash
   py-trees-render -b --name build_map dog.trees.build_map.create_root --kwargs '{"map_path": "map"}'
   ```
5. Our node:
   ```bash
   ros2 run dog dog_node
   ```
