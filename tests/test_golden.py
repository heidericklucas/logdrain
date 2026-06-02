from logdrain.drain import Drain
from logdrain.masking import mask
from logdrain.seed import sample_corpus

# A golden snapshot: the sample corpus must always mine exactly this set of templates, so a
# regression in the parser or masking can't silently change the demo's output.
EXPECTED_TEMPLATES = {
    "Accepted connection from <IP> port <NUM>",
    "Cache miss for key product:<NUM>",
    "Disk usage on <PATH> at <NUM>%",
    "GET <PATH> <NUM> in <NUM> ms",
    "User <*> logged in from session <UUID>",
    "Worker <NUM> processed job <NUM> in <NUM> ms",
}


def test_seed_corpus_mines_a_stable_template_set():
    drain = Drain(depth=4, sim_threshold=0.4)
    for line in sample_corpus():
        drain.add(mask(line))
    assert {cluster.template for cluster in drain.clusters} == EXPECTED_TEMPLATES
