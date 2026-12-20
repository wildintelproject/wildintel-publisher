# Ultralytics NDJSON format

[`basic/dataset.ndjson`](basic/dataset.ndjson) is the same small dataset as [`ultralytics/basic`](../ultralytics/basic/README.md) written in
the [NDJSON format of Ultralytics](https://docs.ultralytics.com/datasets/detect/#ultralytics-ndjson-format): one JSON object per
line, the first one for the dataset (task, name, class names) and one for each image, with its split, its size, its boxes
(`[class_id, x_center, y_center, width, height]`) and the address it can be downloaded from.

The images are not in the file, and the addresses of an export from the Ultralytics Platform are signed and expire. The addresses
of `dataset.ndjson` are made up (`example.org`): it shows the shape of the format, and nothing can be downloaded from it.

To try it for real, [`basic/dataset-local.ndjson`](basic/dataset-local.ndjson) has the same lines with the images at
`http://127.0.0.1:8000/…`. Serve them from this repository, and give the file to the wizard where it asks for the folder, the zip
or the address:

```bash
python -m http.server 8000 --directory examples/ai_datasets/ultralytics/basic
```

The wizard downloads the images, writes the labels and a `data.yaml`, and goes on as with a dataset of [`ultralytics/`](../ultralytics/README.md).
It reads object detection only. If an address has expired, it names the image and asks for a new export.
