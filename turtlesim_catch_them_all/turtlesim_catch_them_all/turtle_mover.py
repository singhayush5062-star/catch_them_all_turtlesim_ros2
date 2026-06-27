#!/usr/bin/env python3
"""
TurtleMover Node
Responsibilities:

- Subscribe to /alive_turtles to detect newly spawned turtles.
- Dynamically create cmd_vel publishers for each turtle.
- Dynamically create pose subscribers for each turtle.
- Track the latest pose of every turtle.
- Maintain random movement commands per turtle (updated every 3-5 seconds).
- Publish /moving_turtles with current poses at continuous rate (20Hz).
- Control movement of all spawned turtles.
Architecture:
- Subscribes: /alive_turtles (TurtleArray with spawn poses)
- Publishes: /moving_turtles (TurtleArray with current poses)
"""

import random
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from turtlesim.msg import Pose
from my_robot_interfaces.msg import Turtle, TurtleArray
from functools import partial
class TurtleMover(Node):
    def __init__(self):
        super().__init__("turtle_mover")
        # Declare configurable parameters for motion behaviour
        self.declare_parameter("min_linear_speed", 0.5)
        self.declare_parameter("max_linear_speed", 2.5)
        self.declare_parameter("min_angular_speed", -2.0)
        self.declare_parameter("max_angular_speed", 2.0)
        self.declare_parameter("direction_change_interval", 4.0)  # seconds (used to compute random 3-5s range)
        self.declare_parameter("publish_rate", 20.0)  # Hz for moving_turtles and cmd publishing

        self.min_linear_speed = float(self.get_parameter("min_linear_speed").value)
        self.max_linear_speed = float(self.get_parameter("max_linear_speed").value)
        self.min_angular_speed = float(self.get_parameter("min_angular_speed").value)
        self.max_angular_speed = float(self.get_parameter("max_angular_speed").value)
        self.direction_change_interval = float(self.get_parameter("direction_change_interval").value)
        self.publish_rate = float(self.get_parameter("publish_rate").value)
        # Track publishers and subscribers
        self.cmd_vel_publishers = {}  # Dict[turtle_name] -> Publisher
        self.pose_subscribers = {}   # Dict[turtle_name] -> Subscription
        self.turtle_poses = {}       # Dict[turtle_name] -> Pose
        self.random_commands = {}    # Dict[turtle_name] -> Twist (random velocity)
        self.command_timers = {}     # Dict[turtle_name] -> time_until_next_update
        # Subscribe to alive turtles list
        self.create_subscription(
            TurtleArray, "/alive_turtles", self.turtle_array_callback, 10)
        # Publisher for moving turtles
        self.moving_turtles_publisher = self.create_publisher(
            TurtleArray, "/moving_turtles", 10)
        
        # Timer to publish moving turtles and publish cmd_vel for each turtle at the configured rate
        self.create_timer(1.0 / self.publish_rate, self.publish_moving_turtles)

        # Timer to drive random-command updates; runs once per second to decrement per-turtle timers
        self.create_timer(1.0, self.update_random_commands)
    def publish_moving_turtles(self):
        """Publish the current poses of all moving turtles at 20Hz.
        Also publishes stored random movement commands to all turtles."""
        # Publish current poses
        msg = TurtleArray()
        for turtle_name, pose in self.turtle_poses.items():
            # Create Turtle message with current pose
            turtle = Turtle()
            turtle.name = turtle_name
            turtle.x = pose.x
            turtle.y = pose.y
            turtle.theta = pose.theta
            msg.turtles.append(turtle)
        
        self.moving_turtles_publisher.publish(msg)
        
        # Publish random movement commands at high frequency (20Hz)
        for turtle_name, cmd in self.random_commands.items():
            if turtle_name in self.cmd_vel_publishers:
                self.cmd_vel_publishers[turtle_name].publish(cmd)

    def turtle_array_callback(self, msg: TurtleArray):
        """
        Callback when alive turtles list is updated.
        
        Dynamically creates publishers and subscribers for new turtles.
        Cleans up resources for removed turtles.
        """
        current_names = set()
        
        # Process all alive turtles
        for turtle in msg.turtles:
            current_names.add(turtle.name)
            
            # Create cmd_vel publisher if needed
            if turtle.name not in self.cmd_vel_publishers:
                self.get_logger().info(f"Creating cmd_vel publisher for {turtle.name}")
                self.cmd_vel_publishers[turtle.name] = self.create_publisher(
                    Twist,
                    f"/{turtle.name}/cmd_vel",
                    10
                )
            
            # Create pose subscriber if needed
            if turtle.name not in self.pose_subscribers:
                self.get_logger().info(f"Subscribing to {turtle.name} pose")
                self.pose_subscribers[turtle.name] = self.create_subscription(
                    Pose,
                    f"/{turtle.name}/pose",
                    partial(self.pose_callback, turtle_name=turtle.name),
                    10
                )
            
            # Initialize random command if needed
            if turtle.name not in self.random_commands:
                cmd = Twist()
                # Pick an initial random command immediately
                cmd.linear.x = random.uniform(self.min_linear_speed, self.max_linear_speed)
                cmd.angular.z = random.uniform(self.min_angular_speed, self.max_angular_speed)
                self.random_commands[turtle.name] = cmd
                # Time until next change (random in ~3-5s window around configured interval)
                low = max(1.0, self.direction_change_interval - 1.0)
                high = self.direction_change_interval + 1.0
                self.command_timers[turtle.name] = random.uniform(low, high)
        
        # Remove turtles that are no longer alive
        removed = set(self.cmd_vel_publishers.keys()) - current_names
        for name in removed:
            self.get_logger().info(f"Removing resources for turtle: {name}")
            
            # Properly destroy publisher
            if name in self.cmd_vel_publishers:
                self.destroy_publisher(self.cmd_vel_publishers[name])
                del self.cmd_vel_publishers[name]
            
            # Properly destroy subscription
            if name in self.pose_subscribers:
                self.destroy_subscription(self.pose_subscribers[name])
                del self.pose_subscribers[name]
            
            # Clean up pose tracking
            if name in self.turtle_poses:
                del self.turtle_poses[name]
            
            # Clean up random command
            if name in self.random_commands:
                del self.random_commands[name]
            if name in self.command_timers:
                del self.command_timers[name]
    def pose_callback(self, pose: Pose, turtle_name: str):
        """Store the latest pose of a turtle."""
        self.turtle_poses[turtle_name] = pose
    def update_random_commands(self):
        """
        Timer callback to update random movement commands.
        
        Generates new random Twist commands every 3-5 seconds per turtle,
        then continuously publishes them at high frequency.
        """
        # Iterate over a static list of keys to avoid mutation issues during iteration
        for turtle_name in list(self.random_commands.keys()):
            # Decrement timer (this function is called at 1Hz)
            self.command_timers[turtle_name] -= 1.0

            if self.command_timers[turtle_name] <= 0.0:
                # Generate new random command using configured speed ranges
                new_cmd = Twist()
                new_cmd.linear.x = random.uniform(self.min_linear_speed, self.max_linear_speed)
                new_cmd.angular.z = random.uniform(self.min_angular_speed, self.max_angular_speed)
                self.random_commands[turtle_name] = new_cmd

                # Next change in ~direction_change_interval +/-1s
                low = max(1.0, self.direction_change_interval - 1.0)
                high = self.direction_change_interval + 1.0
                self.command_timers[turtle_name] = random.uniform(low, high)

                self.get_logger().debug(
                    f"New command for {turtle_name}: v={new_cmd.linear.x:.2f}, w={new_cmd.angular.z:.2f}"
                )
def main(args=None):
    rclpy.init(args=args)
    node = TurtleMover()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()


if __name__ == "__main__":
    main()