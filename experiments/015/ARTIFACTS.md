# E015 artifact storage

The completed paid-storage recovery produced a 188,802,660-byte `results/predictions.jsonl`. Git stores this one artifact as the lossless 52,835,905-byte archive:

`recovery_paid_storage/results/predictions.jsonl.gz`

The original local JSONL is unchanged and ignored by the adjacent `results/.gitignore`. No experiment source, saved response, frozen manifest, report, or historical checksum was changed for packaging.

After a fresh checkout, restore it before running analyses or frozen-artifact checks:

```bash
.venv/bin/python experiments/015/restore_artifacts.py
```

The restore command uses only the Python standard library. It verifies the compressed and expanded SHA-256 hashes and the expanded byte count. It refuses to overwrite an existing file with different content. The expected expanded hash is the same hash recorded by the mechanism review of the completed run.

`compressed_artifacts.json` records both paths, sizes, and hashes. All other result files remain in their original form. The original stopped-run records and the paid-storage recovery remain separate.
