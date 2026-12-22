# Image gallery examples

Drawn shapes, not photographs. See [Image Gallery](../../docs/product-image-gallery.md).

| Example | What to give the wizard | What happens |
|---|---|---|
| `plain-folder/` | the folder | No `gallery.yaml`, no `images/`: fill in the editor |
| `described/` | the folder | The editor comes filled in |
| `cataloged/` | the folder | The editor comes filled in, and `catalog.csv` describes each image: the record has the catalog, the dictionary, the quality report and the methodology |
| `zip/shape-gallery.zip` | the zip | Like `described/` |
| `with-gps/` | the folder | The editor warns that 1 image says where it was taken (a made-up point) |
| `no-images/` | the folder | Refused: no images |
