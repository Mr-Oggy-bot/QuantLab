"""Run Claude's M5-05 assertions unchanged with typed research partitions."""

import json
import sys
from pathlib import Path

import pytest


class PartitionFixture:
    def pytest_collection_modifyitems(self, items):
        modules = {item.module for item in items if "test_m505_" in item.name}
        for module in modules:
            if hasattr(module, "_freeze_assess"):
                module._freeze_assess = self._adapt(module, module.budget(), "a")
            if hasattr(module, "_freeze_and_assess"):
                adapter = self._adapt(module, module.budget(2), "audit")
                module._freeze_and_assess = self._old_result(adapter)

    @staticmethod
    def _old_result(adapter):
        def freeze_and_assess(tmp_path, returns, signals, split):
            frozen, score, _ = adapter(tmp_path, returns, signals, split=split)
            return frozen.score, score

        return freeze_and_assess

    @staticmethod
    def _adapt(module, budget, code_version):
        def freeze_assess(
            tmp_path, returns, signals, *, split=400, start=None, minimum_ic=0.0, tag="d"
        ):
            tape = module.market(returns, signals)
            discovery, _, assessment = tape.chronological_partitions(
                discovery_stop=split,
                validation_stop=split + 3,
                horizon=1,
                embargo=1,
            )
            path = tmp_path / f"{tag}.jsonl"
            with module.Ledger(path) as ledger:
                result = module.discover(
                    discovery,
                    ledger,
                    algorithm="exhaustive",
                    seed=1,
                    budget=budget,
                    code_version=code_version,
                )
                frozen = next(c for c in result.ranked if c.program.inputs == ("signal0",))
                score = module.assess(
                    frozen,
                    assessment,
                    budget,
                    ledger,
                    start=0 if start is None else start,
                    minimum_ic=minimum_ic,
                )
            rows = [json.loads(row) for row in path.read_text(encoding="utf-8").splitlines()]
            return frozen, score, rows

        return freeze_assess


if __name__ == "__main__":
    audits = [str(Path(argument).resolve(strict=True)) for argument in sys.argv[1:]]
    raise SystemExit(pytest.main(["-q", *audits, "-k", "test_m505_"], plugins=[PartitionFixture()]))
