import random

from racing.ai.network import LAYERS, Network, genome_size, random_genome
from racing.ai.preview import OUTPUT_LABELS, frame_inputs, normalise_frames, observe


def frame(inputs: list[float]) -> list[float]:
    return [100.0, 200.0, 0.5, *inputs]


def test_the_forward_pass_returns_every_layer():
    network = Network(random_genome(random.Random(1)))
    layers = network.forward([0.1] * 7)
    assert [len(layer) for layer in layers] == list(LAYERS)
    assert network.activate([0.1] * 7) == layers[-1]


def test_frame_inputs_reads_the_stored_observation():
    stored = [0.5, -0.25, 1.0, 0.2, 0.9, 0.4, 0.0]
    assert frame_inputs(frame(stored)) == stored


def test_a_short_frame_has_no_activations():
    assert frame_inputs([1.0, 2.0, 0.0]) is None
    network = Network(random_genome(random.Random(2)))
    assert observe(network, [1.0, 2.0, 0.0]) is None


def test_observe_produces_bounded_outputs_and_an_intent():
    network = Network(random_genome(random.Random(3)))
    activation = observe(network, frame([0.5] * 7))
    assert activation is not None
    assert len(activation.outputs) == len(OUTPUT_LABELS)
    assert all(-1.0 <= value <= 1.0 for value in activation.outputs)
    throttle, steer = activation.intent
    assert -1.0 <= throttle <= 1.0
    assert -1.0 <= steer <= 1.0


def test_the_inputs_reach_the_first_layer():
    network = Network([0.0] * genome_size())  # zero weights: every output is 0
    activation = observe(network, frame([0.3] * 7))
    assert activation is not None
    assert activation.inputs == [0.3] * 7


def test_a_dict_frame_gives_its_stored_inputs():
    network = Network(random_genome(random.Random(9)))
    stored = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7]
    assert frame_inputs({"inputs": stored}) == stored
    activation = observe(network, {"inputs": stored})
    assert activation is not None
    assert activation.inputs == stored


def test_a_dict_frame_without_inputs_has_no_activation():
    network = Network(random_genome(random.Random(10)))
    assert observe(network, {"cars": [[0.0, 0.0, 0.0]]}) is None


def test_old_list_frames_are_upgraded_to_single_car_frames():
    frames = normalise_frames([[10.0, 20.0, 0.5, *([0.25] * 7)], "junk", [1.0, 2.0]])
    assert len(frames) == 1
    assert frames[0]["cars"] == [[10.0, 20.0, 0.5]]
    assert frames[0]["inputs"] == [0.25] * 7


def test_new_frames_pass_through_untouched():
    frame = {"cars": [[1.0, 2.0, 0.0], [3.0, 4.0, 0.1]], "kills": 2}
    assert normalise_frames([frame]) == [frame]


def test_an_old_frame_without_inputs_still_plays():
    frames = normalise_frames([[5.0, 6.0, 0.0]])
    assert frames[0]["cars"] == [[5.0, 6.0, 0.0]]
    assert "inputs" not in frames[0]
