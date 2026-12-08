"""Counts the images of a folder."""
import sys
from pathlib import Path

if __name__ == "__main__":
    print(sum(p.suffix.lower() in {".jpg", ".png"} for p in Path(sys.argv[1]).rglob("*")))
