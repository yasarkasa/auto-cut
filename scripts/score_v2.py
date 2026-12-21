"""Score the v2 development experiment using exactly the same CLI as v1."""
import score_dev
from v2_core import ROOT, runtime

if __name__=="__main__":
    score_dev.ROOT = ROOT/"eval"
    score_dev.FEAT = ROOT
    score_dev.PRED = ROOT/"predictions"
    score_dev.runtime = runtime
    score_dev.main()

