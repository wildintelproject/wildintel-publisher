"""The adapters of the products."""
# Importing these registers their ProductAdapter (see product.py) as a side effect — done here, once, so that
# product.get_adapter finds every type whichever of the adapters' files is imported first. Not in the module's own
# __init__: importing the domain must load nothing of the adapters.
from wildintel_publisher.modules.products.infrastructure import camtrapdp_adapter as _camtrapdp_adapter  # noqa: F401
from wildintel_publisher.modules.products.infrastructure import software_adapter as _software_adapter  # noqa: F401
from wildintel_publisher.modules.products.infrastructure import yolo_adapter as _yolo_adapter  # noqa: F401
