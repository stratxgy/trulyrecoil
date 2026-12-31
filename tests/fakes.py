"""Shared test doubles."""


class FakeController:
    """In-memory stand-in for mouse.makcu.makcu_controller."""

    def __init__(self, connected: bool = True):
        self.connected = connected
        self.buttons: dict[str, bool] = {}
        self.moves: list[tuple[int, int]] = []
        self.clicks = 0
        self.connect_calls = 0

    def is_connected(self) -> bool:
        return self.connected

    def connect(self):
        self.connect_calls += 1
        return self

    def get_button_state(self, button_name: str) -> bool:
        return bool(self.buttons.get(button_name, False))

    def simple_move_mouse(self, x: int, y: int) -> bool:
        self.moves.append((x, y))
        return True

    def click_lmb(self) -> bool:
        self.clicks += 1
        return True
