"""Print the decisions behind the PRQ-01-in-M6 xfails (run with the subject src on PYTHONPATH)."""

import pathlib
import tempfile

import calibration_lab.prereq_tests.test_prereq_m6_assessment as m


class _Factory:
    def mktemp(self, _name):
        return pathlib.Path(tempfile.mkdtemp())


fam, disc, val = m.frozen.__wrapped__(_Factory())
for src, (r, s) in (("discovery", disc), ("validation", val)):
    for k, (rr, ss) in m._variants(r, s).items():
        rep = m.family.assess_family(fam, m._md(rr, ss, m.PartitionRole.ASSESSMENT))
        o = rep.statistical.outcomes
        eff = round(o[0].effect, 4) if o else None
        adj = round(o[0].adjusted_p, 4) if o else None
        print(src, k, rep.statistical.decision.value, "effect", eff, "adj_p", adj)
