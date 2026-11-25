import numpy as np

from bridge.monitor import Mixer


def test_mixes_sources_and_pads_with_silence() -> None:
    m = Mixer(("agent", "ai"))
    m.push("agent", np.array([0.1, 0.2, 0.3], dtype=np.float32))
    m.push("ai", np.array([0.5], dtype=np.float32))
    np.testing.assert_allclose(m.pull(4), [0.6, 0.2, 0.3, 0.0], rtol=1e-6)
    np.testing.assert_allclose(m.pull(2), [0.0, 0.0])


def test_clips_and_caps_buffer() -> None:
    m = Mixer(("agent", "ai"), max_buffer=2)
    m.push("agent", np.array([0.9, 0.9, 0.9, 0.9], dtype=np.float32))  # only last 2 kept
    m.push("ai", np.array([0.9], dtype=np.float32))
    np.testing.assert_allclose(m.pull(3), [1.0, 0.9, 0.0], rtol=1e-6)
