#!/usr/bin/env python3
"""
TurtleController Node

Responsibilities:
- Subscribe to /turtle1/pose to track the controller turtle's position.
- Subscribe to /moving_turtles to get updates on spawned turtles.
- Continuously find the nearest turtle using greedy behavior.
- Move turtle1 toward the nearest turtle using proportional control.
- Call the catch_turtle service when within threshold distance.

Architecture:
- Subscribes: /turtle1/pose, /moving_turtles
- Publishes: /turtle1/cmd_vel
- Client: catch_turtle service
"""

import math
import rclpy
from functools import partial
from rclpy.node import Node
from turtlesim.msg import Pose
from geometry_msgs.msg import Twist
from my_robot_interfaces.msg import Turtle, TurtleArray
from my_robot_interfaces.srv import CatchTurtle
class TurtleControllerNode(Node):
    def __init__(self):
        super().__init__("turtle_controller")
        # Declare and retrieve parameters (all configurable via YAML)
        self.declare_parameter("catch_closest_turtle_first", True)
        self.declare_parameter("linear_gain", 2.0)
        self.declare_parameter("angular_gain", 6.0)
        self.declare_parameter("catch_distance", 0.5)
        self.declare_parameter("control_loop_rate", 100.0)

        self.catch_closest_turtle_first_ = self.get_parameter("catch_closest_turtle_first").value
        self.linear_gain = float(self.get_parameter("linear_gain").value)
        self.angular_gain = float(self.get_parameter("angular_gain").value)
        self.catch_distance = float(self.get_parameter("catch_distance").value)
        self.control_loop_rate = float(self.get_parameter("control_loop_rate").value)

        # State tracking
        self.turtle_to_catch_: Turtle = None
        self.pose_: Pose = None
        
        # Publisher for turtle1 movement commands
        self.cmd_vel_publisher_ = self.create_publisher(Twist, "/turtle1/cmd_vel", 10)
        
        # Subscribers
        self.pose_subscriber_ = self.create_subscription(
            Pose, "/turtle1/pose", self.callback_pose, 10)
        self.moving_turtles_subscriber_ = self.create_subscription(
            TurtleArray, "/moving_turtles", self.callback_alive_turtles, 10)
        
        # Service client
        self.catch_turtle_client_ = self.create_client(CatchTurtle, "catch_turtle")
        
        # Control loop timer (configured Hz)
        self.control_loop_timer_ = self.create_timer(1.0 / self.control_loop_rate, self.control_loop)

    def callback_pose(self, pose: Pose):
        """Store the latest pose of turtle1."""
        self.pose_ = pose

    def callback_alive_turtles(self, msg: TurtleArray):
        """
        Update the target turtle to catch.
        
        If catch_closest_turtle_first is True, continuously finds the nearest turtle
        using greedy behavior (switches to nearer turtles immediately).
        Otherwise, targets the first turtle in the list.
        """
        if self.pose_ is None:
            return
        
        if len(msg.turtles) > 0:
            if self.catch_closest_turtle_first_:
                # Greedy search: always target the closest turtle
                closest_turtle = None
                closest_turtle_distance = float("inf")  # Use infinity for comparison

                for turtle in msg.turtles:
                    dist_x = turtle.x - self.pose_.x
                    dist_y = turtle.y - self.pose_.y
                    distance = math.sqrt(dist_x * dist_x + dist_y * dist_y)
                    
                    # Update target if this turtle is closer
                    if distance < closest_turtle_distance:
                        closest_turtle = turtle
                        closest_turtle_distance = distance
                
                self.turtle_to_catch_ = closest_turtle
            else:
                # Target the first turtle in the list
                self.turtle_to_catch_ = msg.turtles[0]
        else:
            # No turtles available
            self.turtle_to_catch_ = None

    def control_loop(self):
        """
        Main control loop running at 100Hz.
        
        Uses proportional control to move turtle1 toward the target turtle.
        When within distance threshold (0.5), calls catch_turtle service.
        """
        if self.pose_ is None or self.turtle_to_catch_ is None:
            return

        # Calculate distance and direction to target
        dist_x = self.turtle_to_catch_.x - self.pose_.x
        dist_y = self.turtle_to_catch_.y - self.pose_.y
        distance = math.sqrt(dist_x * dist_x + dist_y * dist_y)

        cmd = Twist()

        if distance > self.catch_distance:
            # Proportional control to approach target
            # Linear velocity proportional to distance
            cmd.linear.x = self.linear_gain * distance

            # Angular velocity to rotate toward target
            goal_theta = math.atan2(dist_y, dist_x)
            diff = goal_theta - self.pose_.theta
            
            # Normalize angle difference to [-pi, pi]
            if diff > math.pi:
                diff -= 2 * math.pi
            elif diff < -math.pi:
                diff += 2 * math.pi
            
            # Proportional angular control
            cmd.angular.z = self.angular_gain * diff
        else:
            # Target reached: stop and call catch service
            cmd.linear.x = 0.0
            cmd.angular.z = 0.0
            self.get_logger().info(f"Target reached: {self.turtle_to_catch_.name}")
            self.call_catch_turtle_service(self.turtle_to_catch_.name)
            self.turtle_to_catch_ = None

        self.cmd_vel_publisher_.publish(cmd)

    def call_catch_turtle_service(self, turtle_name: str):
        """
        Asynchronously call the catch_turtle service.
        
        Args:
            turtle_name: Name of the turtle to catch
        """
        # Wait for service to be available
        while not self.catch_turtle_client_.wait_for_service(1.0):
            self.get_logger().warn("Waiting for catch turtle service...")
        
        # Create and send request
        request = CatchTurtle.Request()
        request.name = turtle_name

        future = self.catch_turtle_client_.call_async(request)
        future.add_done_callback(
            partial(self.callback_call_catch_turtle_service, turtle_name=turtle_name))

    def callback_call_catch_turtle_service(self, future, turtle_name: str):
        """
        Callback for catch_turtle service response.
        
        Args:
            future: Future object from async service call
            turtle_name: Name of the turtle that was caught
        """
        try:
            response: CatchTurtle.Response = future.result()
            if response.success:
                self.get_logger().info(f"Successfully caught turtle: {turtle_name}")
            else:
                self.get_logger().error(f"Failed to catch turtle: {turtle_name}")
        except Exception as e:
            self.get_logger().error(f"Exception in catch service callback: {e}")

def main(args=None):
    rclpy.init(args=args)
    node = TurtleControllerNode()
    rclpy.spin(node)
    rclpy.shutdown()


if __name__ == "__main__":
    main()
