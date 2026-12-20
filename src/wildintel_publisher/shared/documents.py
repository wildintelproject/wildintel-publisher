"""The shape of what is read from or written as JSON or YAML."""
from __future__ import annotations

from typing import Any

# A document whose keys are those of its format. It names what is passed; it does not check its keys or values.
Document = dict[str, Any]
