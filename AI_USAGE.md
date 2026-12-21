# AI use and prior work

Eren defined the project, provided the recordings and editing history, authorized the test and made the product decisions. Recut Türkçe is his pre-existing transcription tool. It ran unchanged. The table identifies the checks actually performed. A tool checking another tool’s output does not constitute independent listening or instructor approval.

| Date | Tool | Contribution | Review or verification |
|---|---|---|---|
| 2026-12-17 | Claude | Reviewed the design and assignment requirements in [CLAUDE-REVIEW.md](docs/CLAUDE-REVIEW.md). | Eren retained the design decisions. Codex used this review to check rubric coverage. |
| 2026-12-19 | Claude | Compiled the [data inventory](docs/VERI-ENVANTERI.md). | Codex subsequently checked source availability and compared reconstructed timelines with published audio. |
| 2026-12-21 | Claude | Prepared tasks 1–3, the independent scorer, hand tests and leakage checks under `evaluation/`. | Codex ran the tests and scorer by CLI, reviewed the split and bootstrap logic and compared outputs. |
| 2026-12-21 | OpenAI Codex | Implemented Premiere extraction, Cutback candidates, Recut calls, word and voiced-gap units, features, development folds, the bounded text variant, model freeze, robustness tests and the one-time held-out run. | Claude independently re-scored the saved test predictions. Eren authorized the held-out run. |
| 2026-12-21 | OpenAI Codex | Implemented the standalone editor, pause estimate, deployment scoring and listening excerpts. | Codex ran unit and waveform checks. Eren specified the standalone product and primary system. No independent listening study was conducted. |
| 2026-12-21 | Claude | Independently re-scored the test, wrote `evaluation/error_breakdown.py` and the report draft. | Codex compared the error tables and audited the draft against saved results. Editorial changes remain with the author. |
| 2026-12-21 | OpenAI Codex | Prepared the [independent review](docs/CODEX-REVIEW.md), post-hoc diagnostics, public inputs, examples, documentation and clean-clone checks. | Codex checked the staged files and replayed the scorer. Eren decides whether to release the repository. |

Whisper generated the transcripts. Word boundaries and signal energy defined units. Premiere timelines supplied the reference labels. The threshold for voiced regions was set 15 dB below median within-word energy in 10 ms frames, with a −60 dBFS floor. The procedure bridged gaps of at most 30 ms outside words and required at least 150 ms of activity. Noise or microphone bleed can pass this test.

A unit counted as a Cutback removal if at least half of its source span was removed. Development word statistics use Turkish lowercasing and stripped boundary punctuation. MECRA 4 labels were withheld from the training tables. The original freeze, later diagnostic calculations and standalone deployment results are identified separately in the repository.
