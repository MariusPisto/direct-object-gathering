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

On the robot's Raspberry Pi, follow [os/README.md](os/README.md) instead.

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

   The launch also starts the `detect` node, which plays the real OAK camera: it runs the YOLOv8 model (`mouse`, `pen`, `remote`, `bottle`) on the image every 100 ms and publishes only the results, on `/detections` (`vision_msgs/Detection2DArray`, boxes normalized 0 to 1 in the centre square of the image). Photos hang on the walls, facing the centre: the mouse on the bottom wall `(0, -2.4)`, the remote on the top wall `(0, 2.4)` and the bottle the farthest from the start, on the upper-right wall `(2.1, 1.2)` (Gazebo coordinates). Drive close with `teleop_keyboard` (a picture must fill most of the image to be detected), then watch:
   ```bash
   ros2 topic echo /detections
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
   mkdir -p ~/DOG_RESSOURCES && ros2 run nav2_map_server map_saver_cli -f ~/DOG_RESSOURCES/map
   ```
4. Full map, built automatically (replaces step 3: do not run both). Starts SLAM, Nav2 and the frontier explorer, then the `build_map` behavior tree explores until no frontier is left, saves the map and drives back to where it started (pass `use_sim_time:=false` on the real robot):
   ```bash
   ros2 launch dog build_map.launch.py use_sim_time:=true
   ```
   Watch the tree live with `py-trees-tree-watcher`. In `turtlebot3_world` the lidar sees the whole arena from the start, so the robot has nothing to explore and stays put; start the simulation with `turtlebot3_house.launch.py` to see it explore.

   Render the tree as an image (writes `build_map.dot`, `.png` and `.svg` in the current folder):
   ```bash
   py-trees-render --name build_map dog.trees.build_map.create_tree --kwargs '{"robot": null, "config": null}'
   ```
5. Patrol on the saved map (needs the simulation from step 1, not step 3 or 4). Nav2 loads the map with AMCL, then the `patrol` tree visits every position of `positions.yaml` in order, returns to `start` and stops:
   ```bash
   ros2 launch dog patrol.launch.py use_sim_time:=true
   ```
   Everything is read from `~/DOG_RESSOURCES` (change it with `resources_dir:=/other/folder`):
   - `map.yaml`, `map.pgm`: the map, written there by step 4.
   - `positions.yaml`: `start` (where the robot is at launch, and where it returns) and the list of `positions` to visit, as `{x, y, yaw}` in the map frame (metres, radians). `(0, 0, 0)` is where the map was built from.

   If a position cannot be reached, the patrol stops there.
6. The whole mission, in one tree (needs the simulation from step 1 only, not steps 3 to 5; pass `use_sim_time:=false` on the real robot):
   ```bash
   ros2 launch dog mission.launch.py use_sim_time:=true
   ```
   If `~/DOG_RESSOURCES/map.yaml` exists (change it with `map_path:=/folder/name`, no extension), Nav2 loads it with AMCL and the robot must start where the map was built from. Otherwise the launch starts SLAM, Nav2 and the frontier explorer, and the robot first builds and saves the map, then drives back to where it started. Then:
   1. **Mark the objects:** click where each object is with RViz's "Publish Point" tool or Foxglove's 3D panel "Publish point" tool. Both publish on `/clicked_point`, in any frame. The `positions` node (started by this launch) converts each click to the map frame and keeps the list, latched on `/object_positions` (`PoseArray`), so the clicks survive a crash of the mission node. Click near the object, not on it (an obstacle cell is not a reachable goal). Numbered spheres on `/object_markers` show the list. Clicking on a sphere (within 0.3 m) removes it, so to move one, click it, then click the new spot. You can add positions while the robot searches.
   2. **Show the object:** hold it in front of the camera. In simulation, drag `start.jpg` (it waits behind the left wall, at `x = -4.2`) in front of the robot with Gazebo's translate tool. The first class detected becomes the target.
   3. The robot visits the positions in order. At each one it turns in 45° steps until the camera sees something. If that is the target, it dances and returns to start (the mission ends). Otherwise, or if a position is unreachable, it goes to the next one. When none are left, it waits for more clicks.

   Follow it on `/robot_status` (current step and what it waits for): `ros2 topic echo /robot_status`. Render the tree with `py-trees-render --name mission dog.trees.mission.create_mission --kwargs '{"robot": null, "config": null}'`.

## Where to change things

- `dog/config/build_map.yaml`: parameters (where the map is saved, tick period).
- `dog/launch/patrol.launch.py`: patrol parameters (resources folder, tick period).
- `dog/dog/trees/`: one tree structure per mission (`build_map.py`, `dance.py`, `patrol.py`). `mission.py` is the whole mission and reuses the `build_map` and `dance` trees.
- `dog/launch/mission.launch.py`: picks the saved map or SLAM, then starts `positions` (`dog/dog/positions_node.py`, the clicked object positions) and `dog_node` (the mission).
- `dog/dog/behaviours.py`: the leaves. They use only the `robot` object, no ROS.
- `dog/dog/robot.py`: the `Robot` node, which owns all ROS topics, services, actions and TF, and `run()`, which ticks a tree.
- `dog/dog/detector.py`: the detector (crop, model, boxes), no ROS. `dog/dog/detect_node.py`: the `detect` node around it (`interval_ms`, `confidence`, `model` parameters). `models/yolov8_pc.pt` is the trained model, `dog/models/yolov8_pc.onnx` its export: `yolo export model=models/yolov8_pc.pt format=onnx imgsz=320 opset=12`, then copy it to `dog/models/`.
- `dog/dog/dog_node.py`, `dog/dog/build_map_node.py`, `dog/dog/dance_node.py`, `dog/dog/patrol_node.py`: one small `main()` per mission, picking its tree.

Try the dance alone, with Nav2 already running: `ros2 run dog dance --ros-args -p use_sim_time:=true`.
