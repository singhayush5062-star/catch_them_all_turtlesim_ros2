# turtlesim_catch_them_all

Lightweight ROS2 (Humble) demo that spawns multiple turtles in turtlesim, moves them randomly,
and controls `turtle1` to greedily catch the closest turtle.

Architecture (kept intentionally simple):

- `turtle_spawner` — spawns turtles, publishes `/alive_turtles`, provides `catch_turtle` service
- `turtle_mover` — subscribes to `/alive_turtles`, publishes `/moving_turtles`, controls spawned turtles
- `turtle_controller` — subscribes to `/moving_turtles` and `/turtle1/pose`, moves `turtle1`, calls `catch_turtle`

Messages:
- `my_robot_interfaces/msg/Turtle.msg` (name, x, y, theta)
- `my_robot_interfaces/msg/TurtleArray.msg` (array of Turtle)

Configuration:
- All runtime parameters live in: `my_robot_bringup/config/catch_them_all_config.yaml`
- The launch file loads that config for all three nodes.

Build (from workspace root):


# from ros2_ws
colcon build
source install/setup.bash


Run (launch brings up turtlesim and all nodes):


ros2 launch my_robot_bringup turtlesim_catch_them_all.launch.xml


Useful checks and commands:

- Show alive turtles topic:


ros2 topic echo /alive_turtles


- Show moving turtles:


ros2 topic echo /moving_turtles


- Call the catch service manually:


ros2 service call /catch_turtle my_robot_interfaces/srv/CatchTurtle "name: 'my_turtle1'"


Git / push example (from the workspace root):


git add src/turtlesim_catch_them_all
git commit -m "Refactor: parameterize nodes, add mover, robust service handling, add README"
git push origin <your-branch>


Notes and tips:
- The launch file is at `my_robot_bringup/launch/turtlesim_catch_them_all.launch.xml` and
  loads `my_robot_bringup/config/catch_them_all_config.yaml` — edit that YAML to tune parameters.
- The package maintains the original architecture and topic/service names so it can be used in
  exercises or teaching material without changing interfaces.

License: add a LICENSE file as appropriate before publishing this repository publicly.
