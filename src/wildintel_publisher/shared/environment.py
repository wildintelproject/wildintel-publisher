"""The two environments of a repository that has a place for testing: ``sandbox`` and ``production``."""
from typing import Literal

Environment = Literal["sandbox", "production"]
