"""Regression tests for simulated chair geometry and input handling."""

import math

import pytest

from wheelchair.cli import practice_steps
from wheelchair.config import SafetyConfig
from wheelchair.controller_families import ControllerFamily
from wheelchair.emulator.controller import EmulatedController
from wheelchair.emulator.safety import EmulatedSafetyMonitor
from wheelchair.factory import create_emulator
from wheelchair.interfaces import ControllerInput, SensorData, WheelchairState
from wheelchair.realistic_factory import (
    create_emulator_with_custom_config,
    create_model_emulator,
    create_realistic_emulator,
)
from wheelchair.wheelchairs.profiles import PROFILES
from wheelchair_controller import MotorDriver, WheelchairController

pytestmark = pytest.mark.safety


def test_footprints_in_both_simulators():
    assert len(PROFILES) == 49
    assert sum(bool(p.source) for p in PROFILES.values()) == 10
    for key, shape in PROFILES.items():
        cfg = create_model_emulator(key).config.wheelchair
        assert (cfg.width, cfg.length) == (shape.width, shape.length)
    assert PROFILES["navigator_pro"].width == pytest.approx(24 * 0.0254)
    assert PROFILES["pw_999ul"].width == 0.59
    assert create_model_emulator("m3_corpus").config.wheelchair.width == 0.79
    with pytest.raises(ValueError):
        create_emulator_with_custom_config({"width": float("nan")})


@pytest.mark.parametrize("factory", [create_emulator, create_realistic_emulator])
def test_disconnect_and_reset_forget_old_commands(factory):
    loop = factory()
    loop.controller.set_input(linear=0.75, deadman_pressed=True)
    loop.step()
    pos = (loop.state.x, loop.state.y)
    loop.controller.disconnect()
    loop.step()
    assert loop.drive.get_motor_speeds() == (0, 0)
    assert loop.state.emergency_stop
    assert (loop.state.x, loop.state.y) == pos
    loop.reset()
    assert not loop.controller.is_connected()
    loop.controller.set_input(linear=0.9, deadman_pressed=True)
    loop.controller.connect()
    assert loop.controller.read_input() == ControllerInput()
    loop.step()
    assert (loop.state.x, loop.state.y) == (0, 0)
    loop.controller.set_input(linear=1, deadman_pressed=True)
    loop.reset()
    assert loop.controller.read_input() == ControllerInput()


def test_end_of_script_and_bad_inputs_neutralize_motion():
    controller = EmulatedController()
    controller.load_script([ControllerInput(linear=1, deadman_pressed=True)])
    assert controller.read_input().linear == 1
    assert controller.read_input() == ControllerInput()
    controller.set_input(linear=math.inf, deadman_pressed=True)
    assert controller.read_input().emergency_stop
    controller.set_controller_family(ControllerFamily.RNET)
    controller.set_raw_signals(axis_y_voltage=math.nan, enable_line=True)
    assert not controller.read_input().deadman_pressed


@pytest.mark.parametrize("direction", [-1, 1])
def test_obstacle_blocks_start_from_rest(direction):
    monitor = EmulatedSafetyMonitor(SafetyConfig())
    state = WheelchairState()
    request = ControllerInput(linear=direction, deadman_pressed=True)
    for distance in (0.1, 0.5, math.inf, math.nan):
        sensors = SensorData(**{"proximity_front" if direction > 0 else "proximity_rear": distance})
        assert not monitor.check_safety(state, sensors, request)
    request.deadman_pressed = False
    assert not monitor.check_safety(state, SensorData(), request)


def test_emergency_stop_has_no_wind_drift():
    loop = create_realistic_emulator(scenario="outdoor")
    loop.controller.set_input(linear=0.8, deadman_pressed=True)
    for _ in range(20):
        loop.step()
    loop.controller.set_input(emergency_stop=True)
    frozen = (loop.state.x, loop.state.y, loop.state.theta)
    for _ in range(25):
        loop.step()
    assert (loop.state.x, loop.state.y, loop.state.theta) == frozen
    assert not loop.state.linear_velocity
    assert not loop.state.angular_velocity


@pytest.mark.parametrize("method", ["move_forward", "move_backward", "turn_left", "turn_right"])
def test_default_mock_preserves_zero_and_rejects_bad_speed(method):
    driver = MotorDriver()
    assert driver.use_mock is True
    ctl = WheelchairController(motor_driver=driver, max_speed=45, turn_speed=45)
    move = getattr(ctl, method)
    move(0)
    assert ctl.current_left_speed == ctl.current_right_speed == 0
    move(100)
    assert abs(ctl.current_left_speed) == abs(ctl.current_right_speed) == 45
    with pytest.raises(ValueError):
        move(math.nan)
    assert ctl.current_left_speed == ctl.current_right_speed == 0
    ctl.cleanup()


def test_ray_intersections_and_profile_specific_clearance():
    sim = create_model_emulator("navigator_pro")
    sensors = sim.sensors
    sensors.config.proximity_noise_stddev = 0
    sensors._world_obstacles = [(1.04, 0, 0.01), (-1, 0, 0.3)]
    assert sensors._cast_lidar_ray(0, 30) == pytest.approx(1.03)
    assert sensors._cast_lidar_ray(math.pi / 2, 30) == 30
    assert sensors._cast_lidar_ray(math.pi, 30) == pytest.approx(0.7)
    sensors._update_proximity_sensors()
    assert sensors.read_sensors().proximity_front == pytest.approx(1.03 - 0.9652 / 2)
    assert sensors.read_sensors().proximity_rear == pytest.approx(0.7 - 0.9652 / 2)
    sensors._world_obstacles = [(0, 0, 0.2)]
    assert sensors._cast_lidar_ray(0, 30) == 0
    sensors._update_proximity_sensors()
    assert sensors.read_sensors().proximity_front == 0
    sensors._world_obstacles = []
    sim.state.theta = math.pi / 3
    sensors.inject_obstacle("left", 0.25)
    assert sensors.read_sensors().proximity_left == pytest.approx(0.25)


def test_testing_scenario():
    sim = create_realistic_emulator(scenario="testing")
    assert sim.sensors.read_sensors().proximity_front is not None
    sim.step()


def test_interactive_mode_moves_only_when_asked(monkeypatch):
    loop = create_emulator()
    commands = iter(["", "w", "q"])

    def prompt(_):
        assert loop.drive.get_motor_speeds() == (0, 0)
        return next(commands)

    monkeypatch.setattr("builtins.input", prompt)
    practice_steps(loop)
    assert 0 < loop.get_stats()["sim_time"] <= 0.26
    assert loop.state.x > 0
    assert loop.drive.get_motor_speeds() == (0, 0)
    assert not loop.controller.read_input().deadman_pressed


def test_invalid_mock_driver_speed_neutralizes_both_outputs():
    driver = MotorDriver()
    driver.set_motor_speed(25, 15)
    with pytest.raises(ValueError):
        driver.set_motor_speed(25, math.nan)
    driver.left_pwm.ChangeDutyCycle.assert_called_with(0)
    driver.right_pwm.ChangeDutyCycle.assert_called_with(0)
    driver.cleanup()


@pytest.mark.parametrize("action", ["pause", "stop"])
def test_pause_and_stop_clear_motion(action):
    loop = create_emulator()
    loop.controller.set_input(linear=1, deadman_pressed=True)
    loop.step()
    assert loop.state.linear_velocity > 0
    getattr(loop, action)()
    assert loop.state.linear_velocity == 0
    assert not loop.state.deadman_active
    loop.resume()
    loop.step()
    assert loop.state.linear_velocity == 0
