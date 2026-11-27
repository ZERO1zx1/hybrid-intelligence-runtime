"""Verify released provenance, training telemetry and frozen test selection."""
import hashlib
import json
import unittest
from pathlib import Path

from eval_spec import COUNT, rows, taxonomy

class Evidence(unittest.TestCase):
    def test_split_provenance(self):
        manifest=json.loads(Path("provenance.json").read_text())
        self.assertEqual(manifest["license"],"CC-BY-4.0")
        groups=[]
        for split in ("train","dev","test"):
            p=Path(split+".jsonl")
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),manifest["generated"][split]["sha256"])
            groups.append({x["normalized_sha256"] for x in rows(split)})
        self.assertFalse(groups[0]&groups[1] or groups[1]&groups[2] or groups[0]&groups[2])
        self.assertEqual(len(rows("test")[:COUNT]),COUNT)
        self.assertEqual(len(taxonomy()),77)

    def test_smoke_checkpoint(self):
        log=[json.loads(line) for line in Path("training.jsonl").read_text().splitlines()]
        steps=[x for x in log if x["event"]=="optimizer_step"]
        self.assertEqual([x["step"] for x in steps],[1,2,3])
        self.assertTrue(all(x["changed_elements"]>0 for x in steps))
        self.assertTrue(all(x["supervised_tokens"]<x["sequence_tokens"] for x in steps))
        self.assertTrue(next(x for x in log if x["event"]=="reload_comparison")["bitwise_equal"])
        self.assertEqual(log[-1]["adapter_sha256"],hashlib.sha256(Path("adapter/adapter_model.safetensors").read_bytes()).hexdigest())

if __name__=="__main__":
    unittest.main()
