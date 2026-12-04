"""The products: what each type (Camtrap DP, YOLO, software) is, and how it is prepared."""
# Importing these registers their ProductAdapter (see infrastructure.product) as a side effect — done here, once, so
# that product.get_adapter finds every type whichever of the module's files is imported first.
from wildintel_publisher.modules.products.infrastructure import camtrapdp_adapter as _camtrapdp_adapter  # noqa: E402,F401
from wildintel_publisher.modules.products.infrastructure import software_adapter as _software_adapter  # noqa: E402,F401
from wildintel_publisher.modules.products.infrastructure import yolo_adapter as _yolo_adapter  # noqa: E402,F401
