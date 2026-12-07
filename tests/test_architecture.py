"""Structural rules from GUIDELINES §2: size, layering and pattern anchors.

A failure here is not a style nit. It means a module grew a second
responsibility, a dependency pointed the wrong way, or a pattern boundary was
cut — the exact forms of drift the guidelines warn about.
"""

from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_LINES = 200  # GUIDELINES G-S5: one responsibility per module

# Dependency ranks from G-S2. An import may only point at an equal or lower rank.
LAYER_RANK = {
    "config": 0,
    "core": 0,
    "world": 1,
    "physics": 1,
    "entities": 2,
    "gameplay": 3,
    "ai": 3,
    "net": 3,
    "controls": 4,
    "render": 4,
    "audio": 4,
    "scenes": 5,
    "track_select": 6,  # app-level support: owns the live track list + baked maps
    "app": 6,
}
PYGAME_ALLOWED = {"app", "track_select", "audio", "controls", "render", "scenes"}


def source_files(*folders: Path):
    for folder in folders:
        for path in sorted(folder.rglob("*.py")):
            if "__pycache__" in path.parts:
                continue
            yield path


def package_of(path: Path) -> str:
    """The top-level racing package a module belongs to."""
    relative = path.relative_to(ROOT / "src" / "racing")
    if len(relative.parts) == 1:
        return relative.stem  # app.py -> "app"
    return relative.parts[0]


def imported_modules(path: Path) -> set[str]:
    """Absolute `racing.*` imports, ignoring annotations-only (TYPE_CHECKING) blocks."""
    tree = ast.parse(path.read_text())
    guarded: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            test = node.test
            name = test.id if isinstance(test, ast.Name) else None
            if name == "TYPE_CHECKING":
                guarded.update(id(child) for child in node.body)
    modules: set[str] = set()
    for node in ast.walk(tree):
        if id(node) in guarded:
            continue
        if isinstance(node, ast.ImportFrom) and node.module and not node.level:
            modules.add(node.module)
        elif isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
    return modules


def test_every_module_stays_under_two_hundred_lines():
    oversized = []
    for path in source_files(ROOT / "src", ROOT / "tests", ROOT / "scripts"):
        lines = len(path.read_text().splitlines())
        if lines >= MAX_LINES:
            oversized.append(f"{path.relative_to(ROOT)} ({lines})")
    assert not oversized, "split these modules: " + ", ".join(oversized)


def test_dependencies_point_one_way():
    violations = []
    for path in source_files(ROOT / "src" / "racing"):
        source = package_of(path)
        source_rank = LAYER_RANK.get(source)
        if source_rank is None:
            continue
        for module in imported_modules(path):
            if not module.startswith("racing."):
                continue
            target = module.split(".")[1]
            target_rank = LAYER_RANK.get(target)
            if target_rank is None or target_rank <= source_rank:
                continue
            violations.append(f"{path.relative_to(ROOT)} ({source}) imports {module} ({target})")
    assert not violations, "dependencies point the wrong way: " + "; ".join(violations)


def test_pygame_stays_at_the_edges():
    violations = []
    for path in source_files(ROOT / "src" / "racing"):
        if package_of(path) in PYGAME_ALLOWED:
            continue
        modules = imported_modules(path)
        if any(module == "pygame" or module.startswith("pygame.") for module in modules):
            violations.append(str(path.relative_to(ROOT)))
    assert not violations, "pygame leaked into the rules: " + ", ".join(violations)


def test_the_patterns_from_the_deck_are_wired_in():
    from racing.app import Game
    from racing.controls.commands import MENU, ControlScheme
    from racing.core.events import EventBus
    from racing.core.fsm import FiniteStateMachine
    from racing.entities.brain import Brain
    from racing.entities.car import Car
    from racing.render.sprites import CarAtlas
    from racing.scenes.base import Scene
    from racing.world.loader import load_track

    # Game Loop: one fixed-step loop, scene switching owned by the app.
    assert hasattr(Game, "_frame")
    assert hasattr(Game, "change_scene")

    # Update Method: entities expose update(dt) through their hooks.
    machine = FiniteStateMachine("idle", {("idle", "go"): "running"})
    assert machine.state == "idle" and machine.handle("go")
    assert machine.state == "running"

    # State: scenes are a protocol every screen implements.
    assert getattr(Scene, "_is_protocol", False)

    # Command: bindings are data, keys map to commands.
    assert isinstance(MENU, ControlScheme) and MENU.bindings

    # Observer / Event Queue: publish now, drain once.
    bus = EventBus()
    bus.publish("lap")
    assert bus.drain() == ["lap"] and bus.drain() == []

    # Flyweight: one cached atlas shared by every car.
    assert isinstance(CarAtlas._cache, dict) and callable(CarAtlas.load)

    # Component: a car is body + brain, not subclasses per driver type.
    assert "body" in Car.__annotations__
    assert hasattr(Brain, "control")

    # Type Object: tracks come from JSON definitions, not classes.
    assert callable(load_track)
