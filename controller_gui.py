"""Console controller. Enter 1 to start and press Ctrl+C to stop."""

import random
import sys
import time
from datetime import datetime

STICK_MIN, STICK_MAX = -32768, 32767
STEP_SECONDS = 0.02
JUMP_SECONDS = 0.08
JUMP_CHANCE = 0.15
COMBAT_CHANCE = 0.4
TACTICAL_SHOT_CHANCE = 0.2
EXTRA_JUMP_CHANCE = 0.1


class Controller:
    def __init__(self, pad, jump_button):
        self.pad = pad
        self.jump_button = jump_button

    def reset(self):
        self.pad.reset()
        self.pad.update()

    def move(self):
        self.pad.left_joystick(
            x_value=random.randint(STICK_MIN, STICK_MAX),
            y_value=random.randint(STICK_MIN, STICK_MAX),
        )
        self.pad.update()

    def look(self, x, y, steps=10):
        # Each sweep starts and ends at neutral.
        if type(steps) is not int or steps < 1:
            raise ValueError("steps must be a positive integer")
        if not all(STICK_MIN <= v <= STICK_MAX for v in (x, y)):
            raise ValueError("Stick position out of range")
        try:
            for i in range(1, steps + 1):
                self.pad.right_joystick(
                    x_value=round(x * i / steps), y_value=round(y * i / steps)
                )
                self.pad.update()
                time.sleep(STEP_SECONDS)
        finally:
            self.pad.right_joystick(x_value=0, y_value=0)
            self.pad.update()

    def shoot(self, duration):
        try:
            self.pad.right_trigger(value=255)
            self.pad.update()
            time.sleep(duration)
        finally:
            self.pad.right_trigger(value=0)
            self.pad.update()

    def jump_and_move(self):
        self.move()
        try:
            self.pad.press_button(button=self.jump_button)
            self.pad.update()
            time.sleep(JUMP_SECONDS)
        finally:
            self.pad.release_button(button=self.jump_button)
            self.pad.update()

    def run_action(self, action):
        try:
            action()
        finally:
            self.reset()

    def human_like_scan(self):
        self.look(random.randint(-16384, 16384), random.randint(-8192, 8192))

    def combat_sequence(self):
        for _ in range(random.randint(1, 3)):
            self.look(random.randint(-8192, 8192), random.randint(-4096, 4096), steps=5)
            self.shoot(random.uniform(0.1, 0.3))

    def natural_movement_sequence(self):
        self.move()
        self.human_like_scan()
        if random.random() < JUMP_CHANCE:
            self.jump_and_move()
        if random.random() < COMBAT_CHANCE:
            self.combat_sequence()

    def tactical_movement(self):
        positions = [(16384, 0), (-16384, 0), (8192, -4096), (-8192, -4096)]
        for x, y in random.sample(positions, random.randint(2, 3)):
            self.look(x, y)
            time.sleep(random.uniform(0.1, 0.3))
            if random.random() < TACTICAL_SHOT_CHANCE:
                self.shoot(random.uniform(0.1, 0.2))

    def run(self):
        actions = [
            (self.natural_movement_sequence, "Natural movement"),
            (self.tactical_movement, "Tactical checking"),
            (self.combat_sequence, "Combat sequence"),
            (self.human_like_scan, "Looking around"),
        ]
        while True:
            action, name = random.choice(actions)
            print(f"{datetime.now():%H:%M:%S} - {name}")
            self.run_action(action)
            time.sleep(random.uniform(0.2, 0.6))
            if random.random() < EXTRA_JUMP_CHANCE:
                self.run_action(self.jump_and_move)


def wait_for_start():
    while input("Enter 1 to start or Ctrl+C to exit: ").strip() != "1":
        print("Please enter 1.")


def main():
    try:
        try:
            import vgamepad as vg
        except ModuleNotFoundError as exc:
            if exc.name != "vgamepad":
                raise
            print("Install vgamepad with python -m pip install -r requirements.txt",
                  file=sys.stderr)
            return 1

        wait_for_start()
        controller = Controller(vg.VX360Gamepad(), vg.XUSB_BUTTON.XUSB_GAMEPAD_A)
        try:
            print("Controller ready. Press Ctrl+C to stop.")
            controller.run()
        finally:
            controller.reset()
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
    except Exception as exc:
        print(f"Controller error ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
