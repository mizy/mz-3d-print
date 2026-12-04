"""Provision pinned public weights from the local HF cache (default) or once online."""
from pathlib import Path
import argparse
import hashlib
import os
import shutil
import tempfile

REPO = "depth-anything/Depth-Anything-V2-Small-hf"
REV = "5426e4f0f36572d16453bbda7a8389317b1bef99"
HASHES = {
    "config.json": "c56698d3643dde1f83ea2212759e6b31a22b8f827246a36dd007ee8a22b3ff75",
    "model.safetensors": "3152477ce0d8d6978d76b995120de97cb5b928701fd0f817769f59e249a16b70",
    "preprocessor_config.json": "d41175c0d889477ca8fc67191e540faef14baf6275157b3fdecf78469e6bbf84",
}
target = Path(__file__).resolve().parents[1] / ".runtime" / "model"

def verified(p, name):
    if not p.is_file():
        return False
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == HASHES[name]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--from-dir", type=Path, help="Directory with the three exact pinned files")
    modes.add_argument("--download", action="store_true", help="Explicitly enable a one-time public model download")
    a = p.parse_args()
    if all(verified(target / name, name) for name in HASHES):
        print("Pinned weights ready (verified locally).")
        return
    if a.download:
        os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
        from huggingface_hub import snapshot_download
        src = Path(snapshot_download(REPO, revision=REV, allow_patterns=list(HASHES)))
    else:
        cache = Path(os.environ.get("HF_HUB_CACHE", Path(os.environ.get("HF_HOME", Path.home()/".cache/huggingface"))/"hub"))
        src = a.from_dir or cache / "models--depth-anything--Depth-Anything-V2-Small-hf" / "snapshots" / REV
    if not all(verified(src / name, name) for name in HASHES):
        p.error("Pinned files are missing or not authentic; try --from-dir or explicitly --download.")
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".models-", dir=target.parent) as tmp:
        for name in HASHES:
            file = Path(tmp) / name
            shutil.copyfile(src / name, file)
            if not verified(file, name):
                raise ValueError("Staged weights failed integrity verification")
        for name in HASHES:
            os.replace(Path(tmp) / name, target / name)
    print("Pinned weights ready. Conversion does not use the network.")

if __name__ == "__main__":
    main()
