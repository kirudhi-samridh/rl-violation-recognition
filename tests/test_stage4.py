import json

import numpy as np

from scripts.stage4_figures import RES, exploratory, read, separation_in_sd


def test_separation_is_in_units_of_the_spread():
    y, s = np.tile([1, 0], 50), np.tile([3., 0., 5., 2.], 25)  # means 4 and 1, both with spread 1
    assert abs(separation_in_sd(y, s) - 3) < 1e-9 and abs(separation_in_sd(y, 10 * s - 7) - 3) < 1e-9


def test_committed_exploratory_numbers_reproduce():
    probes, m1 = read()
    assert len(probes) == len(m1) == 22
    assert exploratory(probes) == json.loads((RES / "stage4_exploratory.json").read_text())
