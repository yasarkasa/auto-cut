"""Check staged Git blobs. Never print the contents of credential candidates."""
import csv, gzip, io, json, re, subprocess, wave
from pathlib import Path
from collections import Counter

allowed={f"examples/tipik_{s}.wav" for s in ("ham","eren","urun")} | {f"examples/listening_{s}.wav" for s in ("raw","tool")}
blocked={"evaluation/results/test/listen_list.csv","evaluation/results/test/top_words.csv"}
schema=set("cand_id episode speaker src_start_s src_end_s dur_s kind label ambiguous in_content_cut split".split())
secret=re.compile(rb"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----|(?:gh[pousr]_|github_pat_|xox[baprs]-|sk-(?:proj-)?|hf_)[a-zA-Z0-9_-]{24,}|AKIA[A-Z0-9]{16}|https?://[^/\s:@]+:[^/\s@]+@|(?i:(?:api[_-]?key|password|access[_-]?token|client[_-]?secret)\s*[:=]\s*['\"]?[\w/+_-]{10,})")

# Inspect the index, including decoded prediction JSON. Avoid printing matched text.
local_path = re.compile(
    # Allow the bare home prefix before a Markdown backtick, but keep named homes.
    rb"(?<![\w./-])(?:~(?:[a-z0-9_.-]+/|/(?!`))|[a-z]:[\\/]|file[:]/+|"
    rb"/(?:Users|sessions|home|root|Volumes|private|var|tmp|mnt|opt|srv|workspace|"
    rb"Applications|Library|Documents|Downloads|Desktop|content|workspaces|run|media)/)",
    re.IGNORECASE,
)
system_path = re.compile(rb"(?<![\w./-])/(?:usr|bin|sbin|etc)/")
cut_fields = "start_frame end_frame start_s end_s score reason cand_id votes".split()


def pdf_text(path, raw):
    """Extract text directly from the staged PDF without logging its contents."""
    try:
        text = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", "-", "-"],
            input=raw, capture_output=True, check=True,
        ).stdout
    except FileNotFoundError:
        raise SystemExit(f"Cannot check {path}: pdftotext (Poppler) is required on PATH.") from None
    except subprocess.CalledProcessError:
        raise SystemExit(f"Cannot check {path}: pdftotext failed.") from None
    if not text.strip():
        raise SystemExit(f"Cannot check {path}: no extractable PDF text.")
    return text


def png_metadata(raw):
    """Compressed pixels can randomly contain drive prefixes. Inspect non-image chunks."""
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Invalid screenshot signature")
    pos = 8
    while pos + 12 <= len(raw):
        size = int.from_bytes(raw[pos:pos+4], "big")
        kind = raw[pos+4:pos+8]
        end = pos + 12 + size
        if end > len(raw):
            raise ValueError("Truncated PNG")
        if kind != b"IDAT":
            yield raw[pos+8:end-4]
        if kind == b"IEND" and end == len(raw):
            return
        pos = end
    raise ValueError("Invalid PNG trailer")


def has_local_path(path, raw):
    if path.suffix.lower() == ".png":
        raw = b"\n".join(png_metadata(raw))
    if path.suffix.lower() == ".command" and raw.startswith(b"#!/bin/zsh\n"):
        raw = raw.split(b"\n", 1)[1]
    # Source files use standard system executables, including interpreter shebangs.
    data = raw.replace(b"<local>/", b"./").replace(b"\\/", b"/")
    return bool(local_path.search(data) or (
        path.suffix.lower() not in {".py", ".sh"} and system_path.search(data)))


def valid_cut_log(raw):
    # A strict schema also blocks renamed text columns and extra unlabelled cells.
    try:
        rows = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        return next(rows, None) == cut_fields and all(len(r) == len(cut_fields) for r in rows)
    except (UnicodeError, csv.Error):
        return False


def main():
    names=subprocess.check_output(["git","ls-files","--stage","-z"]).decode().split("\0")
    files={}
    for record in filter(None,names):
        header,path=record.split("\t",1)
        mode,oid,stage=header.split()
        assert stage=="0" and mode in ("100644","100755"),path
        files[path]=oid
    assert allowed<=files.keys()
    count=Counter()
    problems=[]
    paths=[]
    unsafe_cuts=[]
    with subprocess.Popen(["git","cat-file","--batch"],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as git:
        for name,oid in files.items():
            git.stdin.write((oid+"\n").encode());git.stdin.flush()
            size=int(git.stdout.readline().split()[-1])
            raw=git.stdout.read(size)
            assert git.stdout.read(1)==b"\n"
            path=Path(name)
            ext=path.suffix.lower()
            if ext == ".pdf":
                raw = pdf_text(path, raw)
                count["pdf_text"] += 1
            if name in blocked or (ext in (".wav",".mp3",".flac",".ogg",".m4a",".mp4",".mov",".prproj",".f32",".pcm") and name not in allowed):
                problems.append(("private media/project or text list",name))
            if name in allowed:
                with wave.open(io.BytesIO(raw)) as audio:
                    assert audio.getnframes()<=60*audio.getframerate()
                count["permitted_wav"]+=1
            if ext==".joblib":
                assert re.fullmatch("results/frozen/seed_[0-4].joblib",name) and size<50_000_000
                count["model"]+=1
            if ext==".gz":
                raw=gzip.decompress(raw)
                if name.endswith(".bits.gz"):
                    assert name.startswith("data/public/shuffled/") and len(raw)==100*((13940+7)//8)
                    count["packed_decisions"]+=1
                    continue
                meta,values=json.loads(raw)
                assert len(meta)==3 and name.startswith("data/public/predictions/")
                assert all(len(row)==4 and all(isinstance(v,(float,int)) for v in row) for row in values)
                count["numeric_predictions"]+=1
            if ext not in {".joblib", ".wav"} and has_local_path(path, raw):
                paths.append(name)
            if path.name.lower() in {"kesimler_full.csv", "cuts_full.csv"}:
                unsafe_cuts.append(name)
            if path.name.lower() in {"kesimler.csv", "cuts.csv"}:
                if valid_cut_log(raw):
                    count["text_free_cut_logs"] += 1
                else:
                    unsafe_cuts.append(name)
            if ext == ".csv" and name != "results/data/word_cut_rates.csv":
                # Time-linked transcript words may not be published.
                fields = set(next(csv.reader(io.StringIO(raw.decode("utf-8-sig"))), []))
                if fields & {"mixture", "eren", "semih", "word", "other_words", "text"}:
                    problems.append(("transcript words", name))
            if ext==".jsonl":
                count["unit_tables"]+=1
                for line in raw.splitlines():
                    u=json.loads(line)
                    assert set(u)==schema and u["kind"] in ("word","voiced_gap")
                    count["text_free_rows"]+=1
            if path.name.lower() in (".env","id_rsa","id_ed25519","credentials.json",".netrc") or ext in (".pem",".p12",".key") or secret.search(raw):
                problems.append(("credential pattern",name))
        git.stdin.close()
    print("git ls-files:",len(files),"paths")
    print("allowed WAVs:",", ".join(sorted(allowed)))
    print("counts:",dict(sorted(count.items())))
    print("other media / Premiere / private lists / credential matches:",len(problems))
    print("absolute local paths:",len(paths))
    print("private cut logs / unexpected cut columns:",len(unsafe_cuts))
    if problems or paths or unsafe_cuts:
        raise SystemExit({"restricted": problems, "paths": paths, "cut_logs": unsafe_cuts})
    print("JSONL schema violations: 0")
if __name__=="__main__":main()
