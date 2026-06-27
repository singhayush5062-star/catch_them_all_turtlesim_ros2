# Turtle Node Changes

Planned fixes for the three-node flow:

- `turtle_spawner`: spawn new turtles with `random.uniform(...)` instead of an undefined `self.random`, and keep the alive-turtle list in sync with the kill result.
- `turtle_mover`: create dynamic pose subscriptions for each newly spawned turtle so it can track each turtle's position and publish the moving-turtle list correctly.
- `turtle_controller`: clear the current target when no moving turtles are available so it does not keep chasing a removed turtle.