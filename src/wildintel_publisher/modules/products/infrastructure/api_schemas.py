"""The Pydantic schemas of products that the API takes as they are."""
from wildintel_publisher.modules.products.infrastructure.product import ProductAuthor, ProductLicense
from wildintel_publisher.modules.products.infrastructure.yolo_adapter import YoloEditableMetadata

__all__ = ["ProductAuthor", "ProductLicense", "YoloEditableMetadata"]
