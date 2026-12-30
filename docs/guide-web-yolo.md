# Web App User Guide — AI Dataset

The `wildintel-publisher` web app makes it easy to publish an AI Dataset (a dataset in
YOLO training format) — a step-by-step wizard, screen by screen, with no commands
involved. See the [Publishing Guide](publishing-guide.md) for the concepts referenced
along the way (media modes, locking, the generic pipeline). Before starting, make sure
every repository account you plan to use is ready — see [Before you
start](guide-web.md#before-you-start).

The wizard has four steps, shown in a bar at the top: **Product Type**, **Source**, **Metadata** and
**Publish**. (Camtrap DP has one more, *Package*, which an AI Dataset does not need.) Nothing is published until
the very last button of the last step.

---

## 1. Choose what to publish

On the wizard's first screen, pick **AI Dataset**.

![Choosing the AI Dataset product type](img/web/yolo-product-type.png)

## 2. Select the dataset and check it

The dataset already exists: the app does not produce it, it only reads it. You can give it as a folder, a zip file or
an Ultralytics NDJSON file on this computer, or as the address of a zip or an NDJSON (see [the layouts it can come
in](product-yolo.md#2-raw-dataset-layout)). A folder on this computer is read where it is; for an address, the app
downloads the file into a folder of its own. This step has three parts, like the folder step of wildintel-uploader:
select the dataset, choose the checks and read their results.

### 2.1 Select the dataset

Choose the dataset in the dashed box with **Select folder** (a folder) or **Select file** (a zip or an NDJSON file), or give the
address of a zip or of an NDJSON file under *Import from a direct URL* and press **Import**. The window that opens is the one of
your system; where this computer cannot open it, the app shows its own list of folders. Dropping a folder on the box is not
possible, because a browser does not tell where on the disk it was. Your original files are never modified: the app works on a
copy of `data.yaml`, and the images and labels stay where they are.

As soon as the dataset is chosen, the app reads the structure and lists each requirement: that `data.yaml` is there and valid, that the splits
point to `images/<split>` and the classes are listed, that `nc` matches the declared classes, that the splits have
images, and that the label files are well formed. Anything wrong is shown with its reason.

![Selecting the dataset and reading its structure](img/web/yolo-source-folder.png)

### 2.2 Choose the checks

Deeper checks over every image and label file, and over the images themselves (their content and their EXIF data), each one set to **Skip**, **Warn** (shows the problems but lets you
continue) or **Must pass** (blocks you until it passes):

| Check | Default | What it means |
|---|---|---|
| Every image has a label file | Warn | An image with no label file is read as a background image, which is fine only if that is what it is. |
| Every label file has an image | Warn | A label file with no image of the same name in its split has nothing to describe, and is published as it is. |
| Every declared class appears in the labels | Warn | A class listed in `data.yaml` that no label uses has no examples to learn from. It is only a warning because a class such as *Empty* may have no boxes on purpose. |
| Every label uses a declared class | Must pass | A label with a class id that `data.yaml` does not list cannot be published. |
| No image is in more than one split | Warn | The same image in `train` and in `val` or `test` means the evaluation sees what the model trained on, so its numbers look better than they are. Images are compared by their content, whatever their names. |
| No image is repeated inside a split | Warn | The same image twice in a split weighs more in the training and counts twice in the evaluation. |
| No image has a look-alike in another split | Skip | Photos that look alike without being identical, such as a burst of the same animal shared out between splits, leak as well. It decodes every image, so it takes longer, and it can flag photos that merely look similar. Turn it on when the photos come in bursts. |
| No image carries GPS coordinates | Must pass | The EXIF data of a photo can say where it was taken, and it is published with the image. An image with a latitude or a longitude in it fails the check; remove that data from the images, or set the check to **Warn** if the position is meant to be public. |

All of them start as in the table; change any of them before running the checks. How the four that read the images work is explained in [Content checks](product-yolo.md#content-checks).

![Choosing the checks](img/web/yolo-source-checks.png)

Under the list of checks, **Remove the GPS position from the published images** takes the EXIF position out of what is published. It is off by default and never changes your files: the images are copied into each export and cleaned there. With it ticked, the GPS check passes and says how many images will be cleaned; publishing stops at an image that cannot be read or cleaned. Only the EXIF position is removed: one written elsewhere in the file (XMP) or visible in the picture stays. The choice is kept as `remove_gps: true` in the published `data.yaml`, and a `data.yaml` that already has it starts with the box ticked.

### 2.3 Results

How each check went, with the list of what failed it, and a link to download the report. **Continue** goes on to the
description of the dataset.

![The results of the checks](img/web/yolo-source-results.png)

## 3. Describe the dataset

The metadata step has two parts, one after the other: **1. What are you publishing?** and **Describe your dataset**.
For a new version of a dataset there is one more in between, **Find the previous publication**. Each part stays
locked until the one before it is done; once it is, it shows a summary of what you answered and a pencil to change it.
A row of chips above the heading recalls what was chosen in the steps before.

### 3.1 Is it a new dataset or a new version?

The first part asks it with two cards: *New dataset* (a new record is created in each repository) and *New version of
an existing dataset* (the existing records are linked to their new versions). **Continue** goes on.

![New dataset or new version](img/web/yolo-metadata-kind.png)

For a **new version** there is one more part, **Find the previous publication**:

1. Choose the repository where it was published (Hugging Face Hub, Zenodo or B2SHARE).
2. Type its identifier, or pick it from what you already published there (**List what I published here**, using the
   saved credentials).

    ![Listing what was published in a repository](img/web/yolo-previous-list.png)

3. Press **Find previous publication**. The wizard finds the rest through the links the earlier publish left between
   the repositories, always picking each record's latest version, and lists what it found with a *Found* badge.

    ![The previous publication, found in three repositories](img/web/yolo-previous-found.png)

It then suggests the next version number (and refuses one that isn't newer than the last published one: the numbers are compared as numbers, so `1.10` is newer than `1.9`; see [`version`](product-yolo.md#version)), and
pre-fills every repository's form: the same Hugging Face Hub repository, and the Zenodo/B2SHARE record to create the
new version from. Then it goes on to the description of the dataset (see [3.2](#32-fill-in-the-description)).

For a **new dataset** there is nothing to look for: it goes straight on to the description of the dataset (see
[3.2](#32-fill-in-the-description)). The repository forms hide the fields about a previous publication, and the Hugging
Face Hub form warns if the repository you type already exists.

### 3.2 Fill in the description

The last part, **Describe your dataset**, is a form in four sections, one shown at a time; the list at the top says the
state of each (a green tick when it is ready, *Optional*, or how many fields are filled in):

1. **Overview & Core:** title, version, description, homepage, keywords, language and license. The
   classes and the images per split, read from your files, are shown above them and can't be changed.

    ![Overview & Core](img/web/yolo-describe-overview.png)

2. **Credits & Rights:** the authors (given names, family names, organization, the ROR of the organization, ORCID), the
   publisher and the rights holder.

    ![Credits & Rights](img/web/yolo-describe-credits.png)

3. **Funding & Notes:** an additional funding text, the grants (funder DOI and grant code) and the
   acknowledgements.

    ![Funding & Notes](img/web/yolo-describe-funding.png)

4. **Documentation:** acquisition (with the period when the images were taken), annotation and annotators, inclusion
   criteria, preprocessing, how the splits were made, intended use, personal data, known biases and limitations (all of them
   optional), technical environment, related publications and contact.

    ![Documentation](img/web/yolo-describe-documentation.png)

**Back** and **Continue** move between the sections and are never blocked; the last **Continue**
leaves the step, and it waits until what is required is there (title, description, a version newer
than the last published one, a license and at least one author). Next to them, a line counts the
required fields that are ready.

The given names of an author, the publisher and the rights holder are text fields that suggest the
known ones as you type (those saved in the settings), but accept anything. Each author has its given names and its
family names apart, and both are asked for: the name is written from them (`Ana María López Pérez`), and the repositories and
the citation use the two parts. An author that `data.yaml` gives as a single name is kept as it is until you fill in
both, and the editor says so; so is one picked from the settings, which saves a single name. Picking a known
author fills in their organization; picking a known organization fills in its website and
email. Authors can be reordered by dragging them or with the arrows: they are cited in that
order.

There is no separate "package" step for an AI dataset: **Continue** saves the metadata to the
working copy and goes straight on to choosing the repositories. The images and labels are
copied only when you publish.

### 3.3 Where the form gets its values {#where-the-form-gets-its-values}

The form edits the keys of [`data.yaml`](product-yolo.md#3-metadata) on a copy kept inside the session: your
own dataset directory is never modified. Some of its values come from the settings:

- **Publisher and rights holder** are picked from the organizations configured in `settings.toml`
  (`[[PRODUCT.organizations]]`), the same list Camtrap DP uses.
- **License** is picked from a list of common ones, which fills in its id, full name and URL at once;
  "Other…" lets you type any other. `CC-BY-NC-4.0` is WildINTEL's own policy and is the default.
- **Authors** listed in `data.yaml` are shown as they are. The "Add a saved author…" menu adds, with one click,
  one of the authors saved in the *Authors* section of the settings page (`[[PRODUCT.authors]]` in
  `settings.toml`), and each one stays editable.
- **Additional funding text** is appended to the README's *Funding* section, after the standard text (it is saved as
  `funding` in the copy of `data.yaml`).
- **Additional acknowledgements text** works the same way for the README's *Acknowledgements* section (saved as
  `acknowledgements`): the standard thanks are always included, and your text is appended after them.

In **Settings → Products → AI Dataset** (`[PRODUCT.yolo]` in `settings.toml`) you set what every AI Dataset
starts with:

| Setting | What it does |
|---|---|
| `default_license` | The license the editor proposes, only when the dataset's `data.yaml` has none. `CC-BY-NC-4.0` unless you change it |
| `acknowledgements_suffix` | A text added at the end of the README's *Acknowledgements*, after the dataset's own text. It is added when the README is written and is not saved in each `data.yaml`, so changing it in the settings changes every README written afterwards. The editor shows it under the *Acknowledgements* field |

## 4. Choose where to publish and in what order

The last step, **Publish**, starts with two parts, one after the other.

**1. Where do you want to publish it?** One card per repository. **Zenodo** is mandatory here: it is selected from
the start and cannot be deselected, because its DOI is always the one used to cite the dataset. **Hugging Face
Hub** and **B2SHARE (EUDAT)** are optional alongside it. GBIF is not offered, because it is not a fit for this
product type (see [Publishing to GBIF](publishing-gbif.md#4-what-can-i-publish-here)). **Continue** goes on to the
publish order.

![Choosing the repositories](img/web/yolo-publish-repos.png)

**2. In what order?** The first repository publishes your dataset as it is; each next one continues from what the
one before it produced, for example with the DOI that Zenodo has just created. Reorder them by dragging or with the
arrows. With one repository selected there is nothing to order. Publishing to Zenodo *before* Hugging Face Hub puts
Zenodo's DOI in the Hugging Face citation; publishing to Hugging Face Hub before Zenodo lets Zenodo's record link
back to it.

![Choosing the order](img/web/yolo-publish-order.png)

A YOLO dataset's images always travel together with `data.yaml`: there is no external repository for them to link
to, so the forms do not offer a Mirror/Link choice. Hugging Face Hub gets `data.yaml`, `images/` and `labels/` as
loose files, and Zenodo and B2SHARE get them bundled into a single `yolo.zip` (see what each stores:
[Hugging Face Hub](publishing-hfh-yolo.md), [Zenodo](publishing-zenodo-yolo.md), [B2SHARE](publishing-b2share-yolo.md)).

Between repositories nothing is copied: the images stay in your dataset's folder, and what travels is just
`data.yaml`, the extra files and the folder to read the images from. The last repository hands nothing on, so it
gets no output folder.

## 5. Set the settings

The third step, **Set the settings**, has one numbered panel per repository, in the order you chose. The usual choices
are already filled in: change only what you need. Each panel shows a one-line summary of what it will do, or *Not
reviewed yet*; open it, review its form and confirm. **Back** returns to the panel before it, or to the publish order
from the first one. Each repository has its own form, described field by field, with a screenshot, in its own
page: [Hugging Face Hub](guide-web-hfh.md), [Zenodo](guide-web-zenodo.md), [B2SHARE](guide-web-b2share.md).

![Checking the settings of each repository](img/web/yolo-publish-settings.png)

## 6. Review and publish

The fourth step, **Review and publish**, opens once every repository has been reviewed (the settings then close, summarised, with a
pencil to open them again). It says *Nothing is published until you press the button below*, and it has two things:

- **What to do.** Two choices: **Publish** (the default) and **Practice run**.
  A practice run goes through the whole process without publishing anything: nothing is uploaded or created, the DOIs are made
  up and no tokens are needed, and it leaves the generated files in a folder you can read.
- **Which DOI to cite.** The app does not get a DOI for Hugging Face Hub (the Hub can [generate one](https://huggingface.co/docs/hub/doi) on request), so its citation
  file cites another repository's: Zenodo's, which is mandatory for this product type, with B2SHARE's added as an alternate identifier when it is
  selected too. Unlike Camtrap DP, there is no question to answer here.

Under the choice, a panel **What is going to be published** lists the product, its version, a small flow diagram of the repositories in order and, in a *You’ll get* row, what you end up with, repository by repository. The diagram starts at *Your package* and puts one box per repository. Over each arrow goes what is handed on to the next one: the package as the one before prepared it, or unchanged, depending on what you chose in its settings under *What you get back when it finishes*. The DOIs do not go along the line: when there is more than one repository, a note says that, before any of them is released, they cross their identifiers, so each one cites the DOIs of the others, and is uploaded again if its files changed. A note below it says what pressing the button does: for a real publication, that it creates the records and that a later change is a new version; for a practice run, that nothing is published.

The bar has **Back**, which reopens the settings, and the main button, which reads **Start publishing** (or **Start practice run**).
![Review and publish](img/web/yolo-publish-ready.png)

## 7. Publishing

The fifth step, **Publish**, is a live view. A blue banner says it is working, and the tiles count the repositories published, working and waiting. Under them, one repository after another, in the order you chose, with the one running now ("Publishing to
Zenodo (1 of 3)") and which one is next, or that it is the last. Each repository goes through three steps with their
own progress: *Prepare the files*, *Upload to the repository* and, last, *Publish the repository* on Hugging Face
Hub or *Get the DOI* on Zenodo and B2SHARE. When Zenodo or B2SHARE go before Hugging Face Hub, their DOI is
written into its citation file as part of the run. You can leave the page open and come back.

- **Stop** ends the run after the step that is running. What was already published stays published, and the
  repositories that had not started are not touched.
- **If one fails**, the error is shown with two buttons: **Back**, and **Retry failed repositories**, which runs
  again only those that did not finish.

![Publishing, repository by repository](img/web/yolo-publishing.png)

## 8. When it is done

The fifth step ends with **All done!** (or **Practice run complete!** for a practice run), says when it finished and how
long it took, shows three tiles (the repositories published, the time taken and the DOIs and PIDs minted) and lists **Where it is now**: for each repository, its status (*Published*, or *Simulated*), its
address with **Copy link** and **Open in…** buttons, and its DOI or PID. It also shows **Your copy of the prepared
package**, with an **Open folder** button.

The screen ends with a **What next** panel that asks whether you want to publish something else: **Publish more** goes back to choosing repositories, and **Back to the start** returns to the first step.

![All done](img/web/yolo-done.png)

If Zenodo and/or B2SHARE were published *without* Hugging Face Hub in the same run, a section **Add this DOI to a
dataset published earlier** lets you put the DOI or PID into an already-published Hugging Face Hub export; it
confirms success with a direct link back to it (see
[Zenodo](guide-web-zenodo.md#sync-doi-to-hugging-face-hub)/
[B2SHARE](guide-web-b2share.md#sync-piddoi-to-hugging-face-hub)). It does not need an output folder: it reads the
DOI or PID from the Zenodo/B2SHARE record itself, from the environment and the record id you give, or from the list of
what you published there. If B2SHARE is still pending moderator review, that is shown too: its final PID/DOI is not
known until a moderator approves the submission, which happens outside this wizard run. This section is not available
for a practice run, because it would perform a real Hugging Face Hub upload.

What you published stays listed under **Published** in the top bar, on this computer.

This screen looks the same as [Camtrap DP's](guide-web-camtrapdp.md#9-when-it-is-done), minus the GBIF entry.

## References

- [AI Dataset](product-yolo.md) — the layouts, the `data.yaml` keys and what is published.
- Ultralytics, [Object detection datasets](https://docs.ultralytics.com/datasets/detect/) — the YOLO format the wizard reads.
- Hugging Face, [Digital Object Identifier (DOI)](https://huggingface.co/docs/hub/doi) — the Hub can generate a DOI for a repository on request.
