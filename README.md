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
4. Full map, built automatically (replaces step 3: do not run both). Starts SLAM, Nav2 and the frontier explorer, then the `build_map` behavior tree explores until no frontier is left, saves the map and drives back to where it started (pass `use_sim_time:=false` on the real robot):
   ```bash
   ros2 launch dog build_map.launch.py use_sim_time:=true
   ```
   Watch the tree live with `py-trees-tree-watcher`. In `turtlebot3_world` the lidar sees the whole arena from the start, so the robot has nothing to explore and stays put; start the simulation with `turtlebot3_house.launch.py` to see it explore.

   Render the tree as an image (writes `build_map.dot`, `.png` and `.svg` in the current folder):
   ```bash
   py-trees-render --name build_map dog.tree.create_tree --kwargs '{"robot": null, "config": null}'
   ```
5. Our node:
   ```bash
   ros2 run dog dog_node
   ```

## Where to change things (build_map)

- `dog/config/build_map.yaml`: parameters (where the map is saved, tick period).
- `dog/dog/tree.py`: the tree structures (build map, dance).
- `dog/dog/behaviours.py`: the leaves. They use only the `robot` object, no ROS.
- `dog/dog/robot.py`: the `Robot` node, which owns all ROS topics, services, actions and TF, and `run()`, which ticks a tree.
- `dog/dog/build_map_node.py`, `dog/dog/dance_node.py`: one small `main()` per mission, picking its tree.

Try the dance alone, with Nav2 already running: `ros2 run dog dance --ros-args -p use_sim_time:=true`.
