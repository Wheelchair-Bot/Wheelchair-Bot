# Controller family simulation

The [family classes](../src/wheelchair/controller_families.py) translate invented software inputs into normalized values for tests. The families are R-Net, Shark/DX, VR2/Pilot, LiNX/DX, Q-Logic and a generic example.

A class name does not validate a connector, protocol, electrical range, emergency stop or manufacturer-supported interface. The simulation has no tested adapter for a physical chair. The two folding chair profiles do not select a family. No brand-to-controller mapping or market coverage is asserted.

Use [the shared catalog](wheelchair-support.md) to work with chair dimensions and [the offline practice app](../media/Wheelchair-Bot.html) to compare spoken cues. The [camera timing adapter](comma.md) is separate and receives no joystick data.

For an exact chair, a wheelchair service can document its model revision, seating, accessories, controller and supported assistive options. Keep unverified electronics separate from the rider’s equipment.
