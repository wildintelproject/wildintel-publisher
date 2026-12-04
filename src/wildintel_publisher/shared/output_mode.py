"""What a publish leaves in its output folder, which every repository's request says."""
from typing import Literal

# What ends up in a publish task's final output_dir, used by the frontend to
# chain the next repo's inputDir (see HFHService.start_publish_task
# and its ZenodoService/B2ShareService counterparts):
# - "prepared" (default): only the core Camtrap DP files (datapackage.json/
#   deployments.csv/media.csv/observations.csv), with prepare/upload's
#   modifications applied — none of the repo-specific extras (README,
#   LICENSE, CITATION.cff, checksums, images/, zip) that were also written to
#   the local staging directory.
# - "passthrough": input_dir itself, unchanged — nothing new is written.
OutputMode = Literal["prepared", "passthrough"]
