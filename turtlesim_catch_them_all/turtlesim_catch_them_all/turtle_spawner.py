#!/usr/bin/env python3
"""
TurtleSpawner Node

Responsibilities:
- Spawn turtles at random positions within the turtlesim arena.
- Maintain the list of alive turtles.
- Publish the list of alive turtles (with their spawn poses).
- Provide the catch_turtle service to remove turtles when caught.

Architecture:
- Publishes: /alive_turtles (TurtleArray with spawn poses)
- Service: catch_turtle (CatchTurtle)
"""

import rclpy
from rclpy.node import Node
from functools import partial
import random
import math
from turtlesim.srv import Spawn, Kill
from my_robot_interfaces.msg import Turtle, TurtleArray
from my_robot_interfaces.srv import CatchTurtle

class TurtleSpawnerNode(Node):
    def __init__(self):
        super().__init__("turtle_spawner")
        
        # Declare and retrieve parameters (configurable from YAML)
        self.declare_parameter("turtle_name_prefix", "turtle")
        self.declare_parameter("spawn_frequency", 1.0)
        self.declare_parameter("spawn_x_min", 0.0)
        self.declare_parameter("spawn_x_max", 11.0)
        self.declare_parameter("spawn_y_min", 0.0)
        self.declare_parameter("spawn_y_max", 11.0)

        self.turtle_name_prefix_ = self.get_parameter("turtle_name_prefix").value
        self.spawn_frequency_ = float(self.get_parameter("spawn_frequency").value)
        self.spawn_x_min_ = float(self.get_parameter("spawn_x_min").value)
        self.spawn_x_max_ = float(self.get_parameter("spawn_x_max").value)
        self.spawn_y_min_ = float(self.get_parameter("spawn_y_min").value)
        self.spawn_y_max_ = float(self.get_parameter("spawn_y_max").value)
        
        # State tracking
        self.turtle_counter_ = 0
        self.alive_turtles_ = []  # List of Turtle objects with spawn poses
        
        # Publishers and clients
        self.alive_turtles_publisher_ = self.create_publisher(
            TurtleArray, "alive_turtles", 10)
        self.spawn_client_ = self.create_client(Spawn, "/spawn")
        self.kill_client_ = self.create_client(Kill, "/kill")
        
        # Services
        self.catch_turtle_service_ = self.create_service(
            CatchTurtle, "catch_turtle", self.callback_catch_turtle)
        
        # Timer to spawn new turtles
        self.spawn_turtle_timer_ = self.create_timer(1.0 / self.spawn_frequency_, self.spawn_new_turtle)
    def callback_catch_turtle(self, request: CatchTurtle.Request, 
                             response: CatchTurtle.Response) -> CatchTurtle.Response:
        """
        Service callback to catch and remove a turtle.
        
        Asynchronously calls the kill service. Response success is determined
        by the kill callback.
        """
        self.get_logger().info(f"Catch request for turtle: {request.name}")
        # Dispatch kill asynchronously; report whether request was dispatched
        try:
            self.call_kill_service(request.name)
            response.success = True
        except Exception as e:
            self.get_logger().error(f"Failed to dispatch kill for {request.name}: {e}")
            response.success = False
        return response

    def publish_alive_turtles(self):
        """Publish the current list of alive turtles."""
        msg = TurtleArray()
        msg.turtles = self.alive_turtles_
        self.alive_turtles_publisher_.publish(msg)
        self.get_logger().debug(f"Published {len(self.alive_turtles_)} alive turtles")

    def spawn_new_turtle(self):
        """
        Timer callback to spawn a new turtle at a random position.
        
        Generates random x, y, theta within turtlesim bounds.
        """
        self.turtle_counter_ += 1
        name = self.turtle_name_prefix_ + str(self.turtle_counter_)
        
        # Generate random spawn pose within configured bounds
        x = random.uniform(self.spawn_x_min_, self.spawn_x_max_)
        y = random.uniform(self.spawn_y_min_, self.spawn_y_max_)
        theta = random.uniform(0.0, 2 * math.pi)
        
        self.get_logger().info(f"Spawning turtle '{name}' at ({x:.2f}, {y:.2f})")
        self.call_spawn_service(name, x, y, theta)

    def call_spawn_service(self, turtle_name: str, x: float, y: float, theta: float):
        """
        Asynchronously call the spawn service to create a new turtle.
        
        Args:
            turtle_name: Name of the turtle to spawn
            x: X coordinate
            y: Y coordinate
            theta: Orientation angle
        """
        # Wait for spawn service to be available
        while not self.spawn_client_.wait_for_service(1.0):
            self.get_logger().warn("Waiting for spawn service...")
        
        # Create and populate spawn request
        request = Spawn.Request()
        request.name = turtle_name
        request.x = x
        request.y = y
        request.theta = theta
        
        # Call asynchronously and attach callback
        future = self.spawn_client_.call_async(request)
        future.add_done_callback(
            partial(self.callback_call_spawn_service, 
                   turtle_name=turtle_name, x=x, y=y, theta=theta))

    def callback_call_spawn_service(self, future, turtle_name: str, 
                                   x: float, y: float, theta: float):
        """
        Callback for spawn service response.
        
        On success, adds the turtle to the alive list and publishes update.
        The spawn pose (x, y, theta) is stored in the Turtle message.
        """
        try:
            response: Spawn.Response = future.result()
            if response.name != "":
                self.get_logger().info(f"Successfully spawned turtle: {response.name}")
                
                # Create Turtle message with spawn pose
                new_turtle = Turtle()
                new_turtle.name = response.name
                new_turtle.x = x  # Store spawn position
                new_turtle.y = y
                new_turtle.theta = theta
                
                # Add to alive list and publish
                self.alive_turtles_.append(new_turtle)
                self.publish_alive_turtles()
            else:
                self.get_logger().error(f"Failed to spawn turtle '{turtle_name}'")
        except Exception as e:
            self.get_logger().error(f"Exception in spawn callback: {e}")

    def call_kill_service(self, turtle_name: str):
        """
        Asynchronously call the kill service to remove a turtle.
        
        Args:
            turtle_name: Name of the turtle to kill
        """
        # Wait for kill service to be available
        while not self.kill_client_.wait_for_service(1.0):
            self.get_logger().warn("Waiting for kill service...")
        
        # Create and populate kill request
        request = Kill.Request()
        request.name = turtle_name
        
        # Call asynchronously and attach callback
        future = self.kill_client_.call_async(request)
        future.add_done_callback(
            partial(self.callback_call_kill_service, turtle_name=turtle_name))

    def callback_call_kill_service(self, future, turtle_name: str):
        """
        Callback for kill service response.
        
        The Kill service in turtlesim has no response fields.
        On success, removes the turtle from alive list and publishes update.
        Uses exception handling instead of success flag.
        """
        try:
            # Kill service returns empty response; exception indicates failure
            response: Kill.Response = future.result()
            self.get_logger().info(f"Successfully killed turtle: {turtle_name}")
            
            # Remove turtle from alive list
            for i, turtle in enumerate(self.alive_turtles_):
                if turtle.name == turtle_name:
                    del self.alive_turtles_[i]
                    self.publish_alive_turtles()
                    self.get_logger().info(f"Removed turtle '{turtle_name}' from alive list")
                    break
        except Exception as e:
            self.get_logger().error(f"Failed to kill turtle '{turtle_name}': {e}")

def main(args=None):
    rclpy.init(args=args)
    node = TurtleSpawnerNode()
    rclpy.spin(node)
    rclpy.shutdown()


if __name__ == "__main__":
    main()
