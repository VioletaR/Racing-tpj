"""Saved drivers: listing, selection and layout round-trips."""

from racing.ai.network import LAYERS, LAYERS_POWERUPS, genome_size
from racing.ai.store import cycle_network, list_networks, load_network, save_network


def make_network(folder, generation: int, layers=LAYERS):
    path = folder / f"gen_{generation:03d}.json"
    save_network(path, [0.1] * genome_size(layers), {"generation": generation}, layers)
    return path


def test_networks_are_listed_oldest_first(tmp_path):
    first = make_network(tmp_path, 2)
    second = make_network(tmp_path, 10)
    assert list_networks(tmp_path) == [first, second]
    assert list_networks(tmp_path / "missing") == []


def test_cycling_starts_at_the_newest_and_wraps(tmp_path):
    first = make_network(tmp_path, 1)
    second = make_network(tmp_path, 2)
    files = list_networks(tmp_path)
    assert cycle_network(files, None, 1) == first
    assert cycle_network(files, first, 1) == second
    assert cycle_network(files, second, 1) == first
    assert cycle_network(files, first, -1) == second
    assert cycle_network([], None) is None


def test_an_unknown_selection_falls_back_to_the_newest(tmp_path):
    make_network(tmp_path, 1)
    newest = make_network(tmp_path, 2)
    files = list_networks(tmp_path)
    assert cycle_network(files, tmp_path / "gen_999.json", 1) == files[0]
    assert cycle_network(files, None, 0) == newest


def test_a_wide_network_remembers_its_layout(tmp_path):
    path = make_network(tmp_path, 1, LAYERS_POWERUPS)
    loaded = load_network(path)
    assert loaded is not None
    genome, meta, layers = loaded
    assert layers == LAYERS_POWERUPS
    assert len(genome) == genome_size(LAYERS_POWERUPS)
    assert meta["generation"] == 1
