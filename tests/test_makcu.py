from mouse import makcu


def _reset_controller_state():
    ctrl = makcu.makcu_controller
    ctrl.controller = None
    ctrl.is_connected_flag = False
    ctrl._last_connect_error = None
    with ctrl.button_lock:
        for name in ctrl.button_states:
            ctrl.button_states[name] = False


def test_connect_cleans_up_when_monitoring_setup_fails(monkeypatch):
    class FailingController:
        def __init__(self):
            self.disconnected = False

        def set_button_callback(self, callback):
            raise RuntimeError("monitor setup failed")

        def disconnect(self):
            self.disconnected = True

    created = FailingController()
    _reset_controller_state()
    makcu.makcu_controller.button_states["M4"] = True  # stale state from before
    monkeypatch.setattr(makcu, "create_controller", lambda **kwargs: created)
    try:
        assert makcu.makcu_controller.connect() is None
        assert created.disconnected is True
        assert makcu.makcu_controller.controller is None
        assert makcu.makcu_controller.is_connected_flag is False
        assert not any(makcu.makcu_controller.button_states.values())
    finally:
        _reset_controller_state()


def test_connect_resets_stale_button_states_and_registers_callback(monkeypatch):
    class WorkingController:
        def __init__(self):
            self.callback = None
            self.monitoring = None

        def set_button_callback(self, callback):
            self.callback = callback

        def enable_button_monitoring(self, enabled):
            self.monitoring = enabled

        def disconnect(self):
            pass

    created = WorkingController()
    _reset_controller_state()
    makcu.makcu_controller.button_states["M5"] = True  # stale state
    monkeypatch.setattr(makcu, "create_controller", lambda **kwargs: created)
    try:
        assert makcu.makcu_controller.connect() is created
        assert makcu.makcu_controller.is_connected() is True
        assert created.monitoring is True
        assert not any(makcu.makcu_controller.button_states.values())

        created.callback(makcu.MouseButton.MOUSE4, True)
        created.callback(makcu.MouseButton.LEFT, True)
        assert makcu.makcu_controller.get_button_state("M4") is True
        assert makcu.makcu_controller.get_button_state("LMB") is True
        created.callback(makcu.MouseButton.MOUSE4, False)
        assert makcu.makcu_controller.get_button_state("M4") is False
    finally:
        _reset_controller_state()
