"""What the services say as they work, for the entry point that runs them: the channels of ``shared.output``."""
from __future__ import annotations

from collections.abc import Callable

from wildintel_publisher.shared import output

Say = Callable[[str], None]

# What the command line says: the terminal, the same one for every service.
terminal_say: Say = output.TERMINAL.say

# What the web app says, which has no terminal to print to: the log, in plain text.
log_say: Say = output.LOG.say
