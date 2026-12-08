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

1. Simulation: `turtlebot3_world` with the TurtleBot3 Burger + OAK-D Pro camera, Gazebo and RViz:
   ```bash
   ros2 launch dog cam.launch.py
   ```
   Camera image on `/rgb_camera/image`, view it with `ros2 run rqt_image_view rqt_image_view`.
   
2. Foxglove bridge (optional, then connect Foxglove to `ws://localhost:8765`):
   ```bash
   ros2 launch foxglove_bridge foxglove_bridge_launch.xml
   ```
3. Our node:
   ```bash
   ros2 run dog dog_node
   ```
