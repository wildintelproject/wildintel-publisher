# Roboflow layout

The same small dataset as [`ultralytics/basic`](../ultralytics/basic/README.md) (3 classes: deer, fox and bird; 4 training
images, 2 validation and 2 test), written as Roboflow exports it:

```
basic/
├── data.yaml              train: ../train/images, val: ../valid/images, test: ../test/images
├── README.dataset.txt
├── README.roboflow.txt
├── train/{images,labels}/
├── valid/{images,labels}/     the validation split is called valid
└── test/{images,labels}/
```

| Example | What it is |
|---|---|
| `basic/` | The folder |
| `zip/example-dataset.zip` | `basic/` in a zip |

## Try it

In the web wizard pick **AI Dataset** and give the folder or the zip. The app makes its working copy in the
`images/<split>` layout (the files are linked, not copied, and your folder is not changed), says so in the *Structure* step,
and the rest goes as with any dataset. `valid` is published as `val`.

The command line reads a dataset in place and wants the `images/<split>` layout, so it refuses this folder and says so.
