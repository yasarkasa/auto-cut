"""macOS process footprint accounting, independent of all editing decisions."""
import importlib.metadata
import sys
from pathlib import Path


def enrich(work, report):
    versions = report["versions"]
    for directory, package, key in [("train-packages", "numpy", "early_numpy"),
                                    ("asr-packages", "mlx-whisper", "mlx_whisper")]:
        deps = importlib.metadata.distributions(path=[str(Path(sys.prefix)/directory)])
        versions[key] = next((d.version for d in deps if d.name.lower().replace("_","-") == package),
                             importlib.metadata.version(package) if package == "numpy" else "unknown")
    footprint = []
    for row in report["stages"]:
        folder = work / f"track_{row['track']}" if "track" in row and len(report["tracks"]) > 1 else work
        path = folder/(row["stage"]+".log")
        if path.exists():
            value = next((int(s.split()[0]) for s in path.read_text().splitlines()
                          if "peak memory footprint" in s), None)
            if value is not None:
                row["macos_footprint_bytes"] = value
                footprint.append(value)
    report["max_worker_macos_footprint_bytes"] = max(footprint, default=None)
    return report
