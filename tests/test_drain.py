from logdrain.drain import Drain
from logdrain.masking import mask


def test_identical_lines_collapse_to_one_template():
    drain = Drain()
    drain.add("user logged in")
    _, is_new = drain.add("user logged in")
    assert is_new is False
    assert len(drain.clusters) == 1
    assert drain.clusters[0].size == 2


def test_number_variation_shares_a_template_via_masking():
    drain = Drain()
    _, first = drain.add(mask("received 12 bytes"))
    _, second = drain.add(mask("received 4096 bytes"))
    assert first is True
    assert second is False
    assert len(drain.clusters) == 1
    assert drain.clusters[0].template == "received <NUM> bytes"


def test_trailing_token_variation_generalizes_to_a_wildcard():
    drain = Drain(depth=4)
    drain.add(mask("task 1 failed with timeout"))
    _, is_new = drain.add(mask("task 2 failed with reset"))
    assert is_new is False
    assert len(drain.clusters) == 1
    assert drain.clusters[0].template == "task <NUM> failed with <*>"


def test_structurally_different_lines_make_separate_templates():
    drain = Drain()
    drain.add("alpha beta")
    drain.add("alpha beta gamma delta")
    assert len(drain.clusters) == 2


def test_masking_replaces_ip_number_and_uuid():
    assert mask("conn from 10.0.0.1 ok") == "conn from <IP> ok"
    assert mask("processed id 7 done") == "processed id <NUM> done"
    assert mask("session 00000000-0000-0000-0000-000000000003 open") == "session <UUID> open"
