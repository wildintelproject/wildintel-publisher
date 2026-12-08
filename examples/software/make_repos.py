"""Makes a git repository of each software example, as the Software Application product is cloned from one.

    python examples/software/make_repos.py <empty folder>

It prints the address to give the wizard for each. The repositories of the examples with a CITATION.cff are tagged with
its version.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(target: Path) -> None:
    for source in sorted(p for p in HERE.iterdir() if p.is_dir() and p.name != "__pycache__"):
        repository = target / source.name
        shutil.copytree(source, repository)  # fails if it is there: nothing is overwritten

        def git(*args: str) -> None:
            subprocess.run(
                ["git", "-C", str(repository), "-c", "user.name=Example", "-c", "user.email=example@example.org",
                 "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false", *args],
                check=True, capture_output=True,
            )

        git("init", "-b", "main")
        git("add", ".")
        git("commit", "-m", "Example")
        citation = repository / "CITATION.cff"
        if citation.is_file():
            version = re.search(r"""^version: *['\"]?([^'\"\n]+)""", citation.read_text(), re.M)
            if version:
                git("tag", f"v{version.group(1).strip()}")
        print(f"{source.name}: {repository.resolve().as_uri()}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]))
