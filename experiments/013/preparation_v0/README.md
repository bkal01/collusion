# Initial unstarted preparation snapshot

No target-model request was submitted under this snapshot. Its inventory and token checks passed.

Final static review then moved service-client construction and retry-configuration setup inside the error/cleanup guards. This makes setup failures use the same cleanup and failure-recording path. It did not change questions, labels, prompts, IDs, sampling settings, scoring, or analysis.

This directory preserves the earlier `sampling.py`, `run.py`, inventory manifest, and preflight. Other files listed in the earlier manifest are unchanged. The final rendered-token SHA-256 must equal the earlier one. This is a preparation revision, not a failed sampling protocol or a second run. There are no earlier submissions or costs to carry forward.
