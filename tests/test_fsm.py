from racing.core.fsm import FiniteStateMachine

TRANSITIONS = {
    ("idle", "move"): "walk",
    ("walk", "stop"): "idle",
    ("idle", "die"): "dead",
    ("walk", "die"): "dead",
}


class Recorder:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def enter(self, state: str) -> None:
        self.calls.append(("enter", state))

    def update(self, state: str, dt: float) -> None:
        self.calls.append(("update", state))

    def exit(self, state: str) -> None:
        self.calls.append(("exit", state))


def test_transitions_follow_the_table():
    machine = FiniteStateMachine("idle", TRANSITIONS)
    assert machine.handle("move") is True
    assert machine.state == "walk"
    machine.handle("stop")
    assert machine.state == "idle"
    machine.handle("die")
    assert machine.state == "dead"


def test_unhandled_event_keeps_the_state():
    machine = FiniteStateMachine("dead", TRANSITIONS)
    assert machine.handle("move") is False
    assert machine.state == "dead"


def test_cannot_handle_reports_the_table():
    machine = FiniteStateMachine("idle", TRANSITIONS)
    assert machine.can_handle("move")
    assert not machine.can_handle("jump")


def test_hooks_run_once_in_order():
    recorder = Recorder()
    machine = FiniteStateMachine("idle", TRANSITIONS, recorder)
    machine.handle("move")
    assert recorder.calls == [("enter", "idle"), ("exit", "idle"), ("enter", "walk")]


def test_transition_to_same_state_does_not_reenter():
    recorder = Recorder()
    machine = FiniteStateMachine("idle", TRANSITIONS, recorder)
    machine.handle("move")
    recorder.calls.clear()
    assert machine.handle("move") is False
    assert recorder.calls == []


def test_update_is_forwarded_to_the_active_state():
    recorder = Recorder()
    machine = FiniteStateMachine("idle", TRANSITIONS, recorder)
    machine.update(0.5)
    assert recorder.calls[-1] == ("update", "idle")
