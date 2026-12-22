"""Run the unchanged engine with the project's isolated MLX dependencies."""
import sys
from pathlib import Path

def main():
    # The engine watches stdin for parent exit. The caller keeps a pipe open.
    deps = Path(sys.prefix) / "asr-packages"
    sys.path.insert(0, str(deps))
    from . import transkript
    pcm, model, base, first, transcript = sys.argv[1:]
    status = transkript.main(pcm, model, base, first, sessizligi_cikar=True)
    if status:
        return status
    return transkript.dolgu_main(pcm, base, transcript)

if __name__ == "__main__":
    sys.exit(main())
