#!/usr/bin/env python3
"""
AI-to-Device Control Automation Bridge Prototype
================================================
This script demonstrates a modular bridge connecting text chat inputs
to Android ADB device execution commands with a built-in Kill Switch.

Architecture Components:
1. CommandParser: Parses user natural language into structured actions.
2. SafetyController (Kill Switch): Intercepts execution before every action.
3. ADBExecutor: Translates structured actions into physical ADB shell inputs.
4. AIDeviceBridge: Receives user text and coordinates agent execution.
"""

import subprocess
import json
import time
import os


class SafetyController:
    """Manages safety checks, emergency stops, and kill switch flags."""

    def __init__(self, kill_switch_file="KILL_SWITCH.flag"):
        self.kill_switch_file = kill_switch_file
        self.is_active = True

    def check_safety(self) -> bool:
        """Returns True if safe to proceed; False if kill switch is triggered."""
        if os.path.exists(self.kill_switch_file):
            print("\n[SAFETY ALERT] Emergency Kill Switch triggered via flag file!")
            self.is_active = False
            return False
        if not self.is_active:
            print("\n[SAFETY ALERT] Execution halted. System disarmed.")
            return False
        return True

    def trigger_kill_switch(self):
        """Programmatically trigger the emergency stop."""
        self.is_active = False
        with open(self.kill_switch_file, "w") as f:
            f.write("STOP")
        print("\n[SAFETY] Kill Switch engaged. Created KILL_SWITCH.flag.")

    def reset_kill_switch(self):
        """Reset the safety state for new commands."""
        self.is_active = True
        if os.path.exists(self.kill_switch_file):
            os.remove(self.kill_switch_file)
        print("[SAFETY] Kill Switch disarmed. Ready for input.")


class ADBExecutor:
    """Translates structured actions into Android ADB touch and OS commands."""

    def __init__(self, device_id=None, mock=True):
        self.device_id = device_id
        self.mock = mock

    def execute_adb(self, cmd: list) -> bool:
        """Helper to run ADB shell commands."""
        base_cmd = ["adb"]
        if self.device_id:
            base_cmd.extend(["-s", self.device_id])
        full_cmd = base_cmd + cmd

        if self.mock:
            print(f"  [MOCK ADB EXECUTE] {' '.join(full_cmd)}")
            return True

        try:
            subprocess.run(full_cmd, capture_output=True, text=True, check=True)
            return True
        except Exception as exc:
            print(f"  [ADB ERROR] Command failed: {exc}")
            return False

    def tap(self, x: int, y: int):
        print(f" -> Executing Action: TAP at ({x}, {y})")
        return self.execute_adb(["shell", "input", "tap", str(x), str(y)])

    def swipe(self, x1: int, y1: int, x2: int, y2: int, duration_ms: int = 300):
        print(f" -> Executing Action: SWIPE from ({x1},{y1}) to ({x2},{y2}) [{duration_ms}ms]")
        return self.execute_adb([
            "shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(duration_ms)
        ])

    def type_text(self, text: str):
        print(f" -> Executing Action: TYPE TEXT '{text}'")
        formatted_text = text.replace(" ", "%s")
        return self.execute_adb(["shell", "input", "text", formatted_text])

    def press_button(self, keycode: str):
        print(f" -> Executing Action: KEY EVENT {keycode}")
        return self.execute_adb(["shell", "input", "keyevent", keycode])

    def launch_app(self, package_name: str):
        print(f" -> Executing Action: LAUNCH APP '{package_name}'")
        return self.execute_adb([
            "shell", "monkey", "-p", package_name, "-c", "android.intent.category.LAUNCHER", "1"
        ])


class SimpleActionParser:
    """Mock LLM action parser mapping natural-language text to action plans."""

    @staticmethod
    def parse_prompt_to_plan(prompt: str) -> list:
        normalized = prompt.lower().strip()

        if "open settings" in normalized or "settings" in normalized:
            return [
                {"action": "launch_app", "package": "com.android.settings"},
                {"action": "delay", "seconds": 0.5},
                {"action": "tap", "x": 500, "y": 800},
            ]
        if "scroll down" in normalized or "swipe down" in normalized:
            return [
                {
                    "action": "swipe",
                    "x1": 500,
                    "y1": 1500,
                    "x2": 500,
                    "y2": 500,
                    "duration": 400,
                }
            ]
        if "go home" in normalized or "home button" in normalized:
            return [{"action": "keyevent", "keycode": "KEYCODE_HOME"}]
        if "type" in normalized:
            text_to_type = prompt.split("type")[-1].strip() or "Hello AI"
            return [{"action": "type_text", "text": text_to_type}]

        return [
            {"action": "tap", "x": 500, "y": 1000},
            {"action": "type_text", "text": prompt},
        ]


class AIDeviceBridge:
    """Links chat input, safety checks, and ADB execution."""

    def __init__(self, mock_adb=True):
        self.safety = SafetyController()
        self.executor = ADBExecutor(mock=mock_adb)
        self.parser = SimpleActionParser()

    def process_chat_command(self, user_text: str):
        print(f'\n[CHAT INPUT RECEIVED] User: "{user_text}"')

        if not self.safety.check_safety():
            print("[ABORTED] Refusing execution due to Safety Kill Switch.")
            return

        action_plan = self.parser.parse_prompt_to_plan(user_text)
        print(f"[ACTION PLAN GENERATED] {len(action_plan)} step(s) planned:")
        print(json.dumps(action_plan, indent=2))

        for index, step in enumerate(action_plan, start=1):
            if not self.safety.check_safety():
                print(f"[KILL SWITCH INTERCEPT] Stopped plan at step {index}/{len(action_plan)}.")
                break

            action_type = step.get("action")
            if action_type == "tap":
                self.executor.tap(step["x"], step["y"])
            elif action_type == "swipe":
                self.executor.swipe(
                    step["x1"],
                    step["y1"],
                    step["x2"],
                    step["y2"],
                    step.get("duration", 300),
                )
            elif action_type == "type_text":
                self.executor.type_text(step["text"])
            elif action_type == "keyevent":
                self.executor.press_button(step["keycode"])
            elif action_type == "launch_app":
                self.executor.launch_app(step["package"])
            elif action_type == "delay":
                time.sleep(step.get("seconds", 0.5))

        print("[PLAN COMPLETED] Returned control to user.\n")


if __name__ == "__main__":
    bridge = AIDeviceBridge(mock_adb=True)

    print("=== AI Device Control Automation Bridge Demo ===")
    bridge.process_chat_command("Open settings app")
    bridge.process_chat_command("Type Hello World")

    print("\n--- Testing Emergency Kill Switch ---")
    bridge.safety.trigger_kill_switch()
    bridge.process_chat_command("Scroll down page")
    bridge.safety.reset_kill_switch()
