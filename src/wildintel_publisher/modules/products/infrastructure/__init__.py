"""The adapters of the products."""
# Importing this registers the product types that need nothing from outside (see product.py) — done here, once, so that
# product.get_adapter finds them whichever file is imported first. Camtrap DP and software need something, so
# wiring/products.py registers them. Not in the module's own __init__: importing the domain must load no adapter.
from wildintel_publisher.modules.products.infrastructure import yolo_adapter as _yolo_adapter  # noqa: F401
