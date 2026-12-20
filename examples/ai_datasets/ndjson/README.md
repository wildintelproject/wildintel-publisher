# Ultralytics NDJSON format (not supported yet)

[`basic/dataset.ndjson`](basic/dataset.ndjson) is the same small dataset as [`ultralytics/basic`](../ultralytics/basic/README.md) written in
the [NDJSON format of Ultralytics](https://docs.ultralytics.com/datasets/detect/#ultralytics-ndjson-format): one JSON object per
line, the first one for the dataset (task, name, class names) and one for each image, with its split, its size, its boxes
(`[class_id, x_center, y_center, width, height]`) and the address it can be downloaded from.

The images are not in the file, and the addresses of an export from the Ultralytics Platform are signed and expire. The addresses
here are made up (`example.org`): the example shows the shape of the format, nothing can be downloaded from it.

Reading it is the issue [#130](https://github.com/wildintelproject/wildintel-publisher/issues/130): the wizard would download the images and
arrange them as `images/<split>`, like the Roboflow layout. Until then, Ultralytics converts it to folders with
`ultralytics.data.converter.convert_ndjson_to_yolo`, and the result is an [`ultralytics/`](../ultralytics/README.md) dataset.
