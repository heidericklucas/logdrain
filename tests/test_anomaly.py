from logdrain.anomaly import EwmaDetector


def test_a_noisy_baseline_then_a_spike_is_flagged():
    detector = EwmaDetector(warmup=5, z_threshold=3.0, alpha=0.3)
    for value in [10, 11, 10, 11, 10, 11, 10, 11, 10, 11]:
        assert detector.update(value) is None
    score = detector.update(200)
    assert score is not None
    assert score > 3


def test_a_perfectly_flat_series_never_alarms():
    detector = EwmaDetector(warmup=3)
    for _ in range(10):
        # Zero variance ⇒ no standard deviation ⇒ nothing can be called anomalous.
        assert detector.update(5) is None
