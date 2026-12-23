# Web App User Guide — Image Gallery

The `wildintel-publisher` web app makes it easy to publish an Image Gallery (a set of images, with a catalog that says what each
one is) — a step-by-step wizard, screen by screen, with no commands involved. See the [Publishing Guide](publishing-guide.md) for
the concepts referenced along the way (locking, the generic pipeline). Before starting, make sure every repository account you
plan to use is ready — see [Before you start](guide-web.md#before-you-start).

The wizard has four steps, shown in a bar at the top: **Product Type**, **Source**, **Metadata** and **Publish**. Nothing is
published until the very last button of the last step.

---

## 1. Choose what to publish

On the wizard's first screen, pick **Image Gallery**.

![Choosing the Image Gallery product type](img/web/gallery-product-type.png)

## 2. Select the gallery and check it

The images already exist: the app does not make them, it only reads them. This step has three parts, the same as for an
[AI Dataset](guide-web-yolo.md#2-select-the-dataset-and-check-it): select the gallery, choose the checks, and read the results.

### 2.1 Select the gallery

You can give the images as a folder or a zip file on this computer, or as the address of a zip (see
[the layout they must have](product-image-gallery.md#2-raw-gallery-layout)). A folder on this computer is read where it is; for an
address, the app downloads the zip into a folder of its own, and refuses an address that carries a user and a password.

Choose the images in the dashed box with **Select folder** or **Select file** (a zip), or give the address of a zip under
*Import from a direct URL* and press **Import**; they are read as soon as they are chosen. The app looks for the images, in `images/` or, if there is no such folder, anywhere in the folder; `gallery.yaml` and
`catalog.csv` are optional. If the folder has no images, the reason is shown in red under the field. When it is read, the message
*Images read. Go on to describe them.* appears and **Continue** is enabled.

!!! note "The source is never modified"
    Your original files are never modified: the app works on a copy of `gallery.yaml` and `catalog.csv`, and the images stay
    where they are. What you write in the next step is saved to that copy, not to your folder.

![Selecting the gallery](img/web/gallery-source.png)

### 2.2 Choose the checks

Eight checks look over the images, `catalog.csv` and `gallery.yaml` together, and say where they contradict each other. For each
one you choose how strict it is, as for an AI Dataset:

- **Skip** does not run the check.
- **Warn** shows the problems and lets you go on. It is the default of seven of the eight, because the gallery can be published with them.
- **Must pass** does not let you continue while the check fails. It is the default of the check on the GPS, as for an AI Dataset: a gallery that says it does not publish coordinates should not publish the exact ones by accident. Change it to **Warn** or **Skip** if you do want to go on.

The checks are: every row of the catalog matches an image; every image has a row in the catalog (only when there is a catalog);
every image has its own `image_id`; no image is there twice; every file can be read as an image; every image was taken within the
period of acquisition; no image carries the GPS that `privacy` says is not published; and every image has the license of the
gallery. What each one means is in [Validation](product-image-gallery.md#4-validation). What is wrong in itself (a column that is not
known, a file named twice, a date that is not a date) is not a choice: it stops the gallery when the files are read.

![Choosing the checks](img/web/gallery-source-checks.png)

### 2.3 Results

**Run checks** runs the ones that are not skipped, and the results appear in a table with how each one went and, for a failed
one, how many images or rows fail it. Open a failed one to see the first of them. A failed check set to **Must pass** is shown in
red and blocks **Continue**; one set to **Warn** is shown in amber and does not. In the example, one image carries a license
other than the gallery's, and since that check only warns, you can go on. **Run again** repeats the checks after you correct the
source.

![The results of the checks](img/web/gallery-source-results.png)

There is no report to download for a gallery yet: the same findings are listed under *Checks* at the top of `quality_report.md`
when the record is prepared.

## 3. Describe the gallery

The metadata step has two parts, one after the other: **1. What are you publishing?** and **Describe your gallery**. For a new
version of a gallery there is one more in between, **Find the previous publication**. Each part stays locked until the one
before it is done; once it is, it shows a summary of what you answered and a pencil to change it. A row of chips above the
heading recalls what was chosen in the steps before.

### 3.1 Is it new or a new version?

The first part asks it with two cards: *New dataset* (a new record is created in each repository) and *New version of an
existing dataset* (the existing records are linked to their new versions). The cards say *dataset* because they are the same
for every product type; for a gallery they mean a new gallery or a new version of a gallery.

![New or new version](img/web/gallery-metadata-kind.png)

For a **new version** there is one more part, **Find the previous publication**:

1. Choose the repository where it was published (Hugging Face Hub, Zenodo or B2SHARE).
2. Type its identifier, or pick it from what you already published there (**List what I published here**, using the saved
   credentials).

    ![Listing what was published in a repository](img/web/gallery-previous-list.png)

3. Press **Find previous publication**. The wizard finds the rest through the links the earlier publish left between the
   repositories, always picking each record's latest version, and lists what it found with a *Found* badge.

    ![The previous publication, found in three repositories](img/web/gallery-previous-found.png)

It then suggests the next version number, and refuses one that is not newer than the last published one (the numbers are
compared as numbers, so `1.10` is newer than `1.9`; see [`version`](product-image-gallery.md#version)). Every repository's form
is pre-filled: the same Hugging Face Hub repository, and the Zenodo or B2SHARE record to create the new version from.

For a **new gallery** there is nothing to look for: it goes straight on to the description. The repository forms hide the fields
about a previous publication, and the Hugging Face Hub form warns if the repository you type already exists.

### 3.2 Fill in the description

The last part, **Describe your gallery**, is a form in five sections, one shown at a time. Above it a note says that *your
changes are saved to a working copy* and the original folder is never changed, and a line says how many images there are and how
much they weigh. The list at the top says the state of each section: a green tick when what it requires is there, *Required*
while it is not, and *Optional* or the number of fields filled in for the rest. Each field is explained, with its example, in
[the fields of `gallery.yaml`](product-image-gallery.md#32-the-fields).

If some images say where they were taken (GPS in their EXIF data), a yellow warning says how many, and that they are published
as they are unless the positions are removed, as asked in *Method & Privacy*.

1. **Overview & Core:** the [title](product-image-gallery.md#title), [description](product-image-gallery.md#description),
   [version](product-image-gallery.md#version) and [license](product-image-gallery.md#license) (an SPDX identifier, with
   suggestions as you type), the [language](product-image-gallery.md#language), the
   [keywords](product-image-gallery.md#keywords) (separated by commas) and the [credit](product-image-gallery.md#credit).

    ![Overview & Core](img/web/gallery-describe-overview.png)

2. **Credits & Rights:** the [authors](product-image-gallery.md#authors), each with its given names and its family names (both are needed), an
   affiliation, an ORCID and the ROR of the affiliation (**+ Add an author** adds a row and **Remove** takes one out; an author
   that `gallery.yaml` gives as a single name stays as it is, with a note that says how to split it), the
   [contact](product-image-gallery.md#contact) (name and email) and the
   [other contributors](product-image-gallery.md#contributors), each with a name, a role and an affiliation.

    ![Credits & Rights](img/web/gallery-describe-credits.png)

3. **Funding & Related works:** the [grants](product-image-gallery.md#grants) (the DOI of the funder, the code of the grant, and
   the funder and the project, which are optional), the
   [related publications](product-image-gallery.md#related_publications) (a citation and a DOI each) and the
   [related works](product-image-gallery.md#related_works): a DOI or an address, the relation (`isDerivedFrom`,
   `isSupplementTo`…) and the kind of work (dataset, software, model…).

    ![Funding & Related works](img/web/gallery-describe-related.png)

4. **Method & Privacy:** how the images were obtained ([`acquisition`](product-image-gallery.md#acquisition): area, method, the
   dates it began and ended, protocol and devices, one per line), how they were chosen
   ([`selection`](product-image-gallery.md#selection)) and what was done to them
   ([`processing`](product-image-gallery.md#processing)), the [thumbnails](product-image-gallery.md#thumbnails) (the longest
   side in pixels; empty for none) and the [privacy](product-image-gallery.md#privacy): what is done to the coordinates of the
   catalog (*exact*, *generalized* or *omitted*), whether to remove the GPS position from the EXIF data of the published
   images, and notes, and the [ethics](product-image-gallery.md#ethics).

    ![Method & Privacy](img/web/gallery-describe-method.png)

5. **Catalog:** the table that edits `catalog.csv`, with a row per image. It is explained next.

    ![Catalog](img/web/gallery-describe-catalog.png)

A field that is wrong is marked, with what is expected: the version must be newer than the last published one, a thumbnail size
must be a whole number between 32 and 1024, the contact email must be an email, each grant needs the DOI of its funder and its
code, and an author's ORCID or ROR must be valid.

#### The catalog

The **Catalog** section is a table with a row per image and the columns you choose to show: the checkboxes under *Columns
shown* are the [columns of `catalog.csv`](product-image-gallery.md#33-the-catalogcsv-file) (`title`, `caption`, `alt_text`,
`species`, `tags`, `captured_at`, `creator`, `source`, `credit`, `copyright_holder`, `license`…). What you leave empty is
described by what the image says of itself (its format, size and hash, see
[3.4](product-image-gallery.md#34-what-the-images-say-of-themselves)).

- A box to **filter by name**, and 25 rows a page, with **Previous** and **Next page**.
- A line says how many images there are and how many *still lack alt text or a creator*.
- **Import a CSV** replaces the catalog with the file, and refuses one with a column that is not known, saying which.
- **Export the CSV** downloads what the table holds.
- If the file has rows that match no image, they are listed under the table and **Remove** takes them out.

Nothing is written until **Save the catalog** is pressed, and **Continue** stays disabled while there are changes not saved. The
`catalog.csv` of your folder is copied into the working copy, where the editor changes it: the folder is never written.

The **Continue** button, at the bottom, leaves the step: it waits until what is required is there (a title, a description, a
version newer than the last published one, a license and at least one author with a name) and nothing is marked as wrong. It saves
the description to the working copy and goes straight on to choosing the repositories. **Back** returns to the part before it.

The editor does not show the publisher, the rights holders or the license of the metadata. If your `gallery.yaml` has them, they
are kept as they are; to add or change them, edit the file ([`publisher`](product-image-gallery.md#publisher),
[`copyright_holders`](product-image-gallery.md#copyright_holders),
[`metadata_license`](product-image-gallery.md#metadata_license)).

## 4. Choose where to publish and in what order

The last step, **Publish**, starts with two parts, one after the other.

**1. Where do you want to publish it?** One card per repository. **Zenodo** is mandatory here: it is selected from the start and
cannot be deselected, because its DOI is always the one used to cite the gallery. **Hugging Face Hub** and **B2SHARE (EUDAT)**
are optional alongside it. GBIF is not offered, because it is not a fit for this product type (see
[Publishing to GBIF](publishing-gbif.md#4-what-can-i-publish-here)). **Continue** goes on to the publish order.

![Choosing the repositories](img/web/gallery-publish-repos.png)

**2. In what order?** The first repository publishes your gallery as it is; each next one continues from what the one before it
produced, for example with the DOI that Zenodo has just created. Reorder them by dragging or with the arrows. With one
repository selected there is nothing to order. Publishing to Zenodo *before* Hugging Face Hub puts Zenodo's DOI in the Hugging
Face citation; publishing to Hugging Face Hub before Zenodo lets Zenodo's record link back to it.

![Choosing the order](img/web/gallery-publish-order.png)

The images always travel with the gallery: they are local files with no other host, so the forms do not offer a Mirror/Link
choice. Hugging Face Hub gets `gallery.yaml`, `catalog.csv` and `images/` as loose files, with the documents in a
`documentation/` folder; Zenodo and B2SHARE get them bundled in a single `image_gallery.zip`, with the documents beside it (see
[what each stores](product-image-gallery.md#6-where-it-can-be-published)).

## 5. Set the settings

The third step, **Set the settings**, has one numbered panel per repository, in the order you chose. The usual choices are already
filled in: change only what you need. Each panel shows a one-line summary of what it will do, or *Not reviewed yet*; open it,
review its form and confirm. **Back** returns to the panel before it, or to the publish order from the first one. A panel says
what gets uploaded (for Zenodo and B2SHARE: *All the images, in one zip. Linking isn't available because they are local files
with no other host.*) and what you get back when it finishes, which the next repository starts from. Each repository has its own
form, described field by field, with a screenshot, in its own page: [Hugging Face Hub](guide-web-hfh.md),
[Zenodo](guide-web-zenodo.md), [B2SHARE](guide-web-b2share.md).

![Checking the settings of each repository](img/web/gallery-publish-settings.png)

## 6. Review and publish

The fourth step, **Review and publish**, opens once every repository has been reviewed (the settings then close, summarised, with a
pencil to open them again). It says *Nothing is published until you press the button below*, and it has one thing to ask:

- **What to do.** Two choices: **Publish** (the default) and **Practice run**. A practice run goes through the whole process without
  publishing anything: nothing is uploaded or created, the DOIs are made up and no tokens are needed, and it leaves the generated files
  in a folder you can read.

Under the choice, a panel **What is going to be published** lists the product, its version, a small flow diagram of the repositories in order and, in a *You’ll get* row, what you end up with, repository by repository. The diagram starts at *Your package* and puts one box per repository. Over each arrow goes what is handed on to the next one: the package as the one before prepared it, or unchanged, depending on what you chose in its settings under *What you get back when it finishes*. The DOIs do not go along the line: when there is more than one repository, a note says that, before any of them is released, they cross their identifiers, so each one cites the DOIs of the others, and is uploaded again if its files changed. A note below it says what pressing the button does: for a real publication, that it creates the records and that a later change is a new version; for a practice run, that nothing is published.

The bar has **Back**, which reopens the settings, and the main button, which reads **Start publishing** (or **Start practice run**).

![Review and publish](img/web/gallery-publish-ready.png)

## 7. Publishing

The fifth step, **Publish**, is a live view. A blue banner says it is working, and the tiles count the repositories published, working and waiting. Under them, one repository after another, in the order you chose, with the one running now ("Publishing to Zenodo (1 of
3)") and which one is next, or that it is the last. Each repository goes through three steps with their own progress:
*Prepare the files*, *Upload to the repository* and, last, *Publish the repository* on Hugging Face Hub or *Get the DOI* on
Zenodo and B2SHARE. When Zenodo or B2SHARE go before Hugging Face Hub, their DOI is written into its citation file as part of the
run. You can leave the page open and come back.

- **Stop** ends the run after the step that is running. What was already published stays published, and the repositories that
  had not started are not touched.
- **If one fails**, the error is shown with two buttons: **Back**, and **Retry failed repositories**, which runs again only
  those that did not finish.

![Publishing, repository by repository](img/web/gallery-publishing.png)

## 8. When it is done

The fifth step ends with **All done!** (or **Practice run complete!** for a practice run), says when it finished and how long it
took, and lists **Where it is now**: for each repository, its status (*Published*, or *Simulated*), its address with **Copy
link** and **Open in…** buttons, and its DOI or PID. It also shows **Your copy of the prepared package**, with an **Open
folder** button.

The screen ends with a **What next** panel that asks whether you want to publish something else: **Publish more** goes back to choosing repositories, and **Back to the start** returns to the first step.

![All done](img/web/gallery-done.png)

If Zenodo and/or B2SHARE were published *without* Hugging Face Hub in the same run, a section **Add this DOI to a dataset
published earlier** (it says *dataset* for every product type) lets you put the DOI or PID into an already-published Hugging Face
Hub export (see [Zenodo](guide-web-zenodo.md#sync-doi-to-hugging-face-hub) and
[B2SHARE](guide-web-b2share.md#sync-piddoi-to-hugging-face-hub)). It is not available for a practice run, because it would
perform a real Hugging Face Hub upload.

What you published stays listed under **Published** in the top bar, on this computer.

## References

- [Image Gallery](product-image-gallery.md) — the layout, the keys of `gallery.yaml`, the columns of `catalog.csv` and what is
  published.
- Hugging Face, [Dataset cards](https://huggingface.co/docs/hub/datasets-cards) — the description the wizard writes for the Hub.
- Hugging Face, [Digital Object Identifier (DOI)](https://huggingface.co/docs/hub/doi) — the Hub can generate a DOI for a
  repository on request.
- [W3C WCAG 2.2, text alternatives](https://www.w3.org/TR/WCAG22/#text-alternatives) — what the alternative text of the catalog
  is for.
