"""Table-driven finite state machine (see Presentation 5).

The machine owns every state change: transitions are data, ``change`` is the only
place that assigns the current state, and lifecycle hooks run exactly once.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable


@runtime_checkable
class StateHooks(Protocol):
    """Lifecycle hooks invoked by :class:`FiniteStateMachine`."""

    def enter(self, state: str) -> None: ...

    def update(self, state: str, dt: float) -> None: ...

    def exit(self, state: str) -> None: ...


class FiniteStateMachine:
    """A deterministic FSM keyed by ``(state, event)`` pairs.

    Unhandled events leave the state unchanged, which is the documented default
    policy: no implicit fallthrough, no exceptions for unknown input.
    """

    def __init__(
        self,
        initial: str,
        transitions: Mapping[tuple[str, str], str],
        hooks: StateHooks | None = None,
    ) -> None:
        self._state = initial
        self._transitions = dict(transitions)
        self._hooks = hooks
        if hooks is not None:
            hooks.enter(initial)

    @property
    def state(self) -> str:
        return self._state

    def can_handle(self, event: str) -> bool:
        return (self._state, event) in self._transitions

    def handle(self, event: str) -> bool:
        """Apply ``event``; return ``True`` when the state changed."""
        target = self._transitions.get((self._state, event))
        if target is None or target == self._state:
            return False
        self.change(target)
        return True

    def change(self, target: str) -> None:
        """Move to ``target``, running ``exit`` then ``enter`` exactly once."""
        if target == self._state:
            return
        if self._hooks is not None:
            self._hooks.exit(self._state)
        self._state = target
        if self._hooks is not None:
            self._hooks.enter(target)

    def update(self, dt: float) -> None:
        if self._hooks is not None:
            self._hooks.update(self._state, dt)
