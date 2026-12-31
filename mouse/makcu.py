"""MAKCU hardware mouse controller wrapper."""
from __future__ import annotations

import logging
import threading
import time

from makcu import MouseButton, create_controller

logger = logging.getLogger(__name__)

BUTTONS = {
    "LMB": MouseButton.LEFT,
    "RMB": MouseButton.RIGHT,
    "MMB": MouseButton.MIDDLE,
    "M4": MouseButton.MOUSE4,
    "M5": MouseButton.MOUSE5,
}


class makcu_controller:
    """Static wrapper around the MAKCU controller with button-state monitoring."""

    controller = None
    button_states = {
        "LMB": False,
        "RMB": False,
        "MMB": False,
        "M4": False,
        "M5": False,
    }
    connection_lock = threading.Lock()
    button_lock = threading.Lock()
    is_connected_flag = False
    _last_connect_error = None

    @staticmethod
    def is_connected() -> bool:
        with makcu_controller.connection_lock:
            return (
                makcu_controller.is_connected_flag
                and makcu_controller.controller is not None
            )

    @staticmethod
    def connect():
        with makcu_controller.connection_lock:
            if (
                not makcu_controller.is_connected_flag
                and makcu_controller.controller is not None
            ):
                try:
                    makcu_controller.controller.disconnect()
                except Exception:
                    pass
                makcu_controller.controller = None

            if makcu_controller.controller is None:
                created = None
                try:
                    created = create_controller(debug=False, auto_reconnect=True)
                    makcu_controller.controller = created
                    with makcu_controller.button_lock:
                        for name in makcu_controller.button_states:
                            makcu_controller.button_states[name] = False

                    def on_button_event(button: MouseButton, pressed: bool):
                        with makcu_controller.button_lock:
                            for name, btn in BUTTONS.items():
                                if btn == button:
                                    makcu_controller.button_states[name] = pressed
                                    break

                    created.set_button_callback(on_button_event)
                    created.enable_button_monitoring(True)
                    makcu_controller.is_connected_flag = True
                    makcu_controller._last_connect_error = None
                    logger.info("MAKCU controller connected")
                except Exception as e:
                    message = str(e)
                    # Log repeated reconnect failures (every 0.5 s) only once.
                    if message != makcu_controller._last_connect_error:
                        logger.warning("MAKCU connection error: %s", e)
                        makcu_controller._last_connect_error = message
                    else:
                        logger.debug("MAKCU connection error: %s", e)
                    if created is not None:
                        try:
                            created.disconnect()
                        except Exception:
                            pass
                    with makcu_controller.button_lock:
                        for name in makcu_controller.button_states:
                            makcu_controller.button_states[name] = False
                    makcu_controller.is_connected_flag = False
                    makcu_controller.controller = None
                    return None

            return makcu_controller.controller

    @staticmethod
    def click_lmb() -> bool:
        """Send a full LMB press+release cycle using individual commands."""
        if not makcu_controller.is_connected():
            return False
        mck = makcu_controller.controller
        try:
            mck.release(MouseButton.LEFT)
            time.sleep(0.005)
            mck.press(MouseButton.LEFT)
            time.sleep(0.005)
            mck.release(MouseButton.LEFT)
            return True
        except Exception as e:
            logger.warning("MAKCU click cycle error: %s", e)
            makcu_controller.is_connected_flag = False
            return False

    @staticmethod
    def simple_move_mouse(x: int, y: int) -> bool:
        if not makcu_controller.is_connected():
            return False
        try:
            makcu_controller.controller.move(x, y)
            return True
        except Exception as e:
            logger.warning("MAKCU move error: %s", e)
            makcu_controller.is_connected_flag = False
            return False

    @staticmethod
    def get_button_state(button_name: str) -> bool:
        with makcu_controller.button_lock:
            return makcu_controller.button_states.get(button_name, False)
