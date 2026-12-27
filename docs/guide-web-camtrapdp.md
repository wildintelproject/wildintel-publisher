# Web App User Guide — Camtrap DP

The `wildintel-publisher` web app makes it easy to publish a Camtrap DP package — a step-by-step wizard, screen by screen, with
no commands involved. See the [Publishing Guide](publishing-guide.md) for the concepts referenced along the way (publishing
modes, locking, the generic pipeline), and [Camtrap DP](product-camtrapdp.md) for what this product type actually is. Before
starting, make sure every repository account you plan to use is ready — see [Before you start](guide-web.md#before-you-start).

The wizard has five steps, shown in a bar at the top: **Product Type**, **Source**, **Metadata**, **Package** and **Publish**.
Nothing is published until the very last button of the last step.

---

## 1. Choose what to publish

On the wizard's first screen, pick **Camtrap DP**.

![Choosing the Camtrap DP product type](img/web/camtrapdp-product-type.png)

## 2. Select the package and check it

The **Source** step offers three ways to get a package:

![The three sources of a Camtrap DP package](img/web/camtrapdp-source.png)

- **Folder, zip or URL**: a package that is already available, as a folder or a zip file on this computer, or as the address of
  a zip. It is read and checked in the three parts described below.
- **Trapper Instance**: fetch the package from a Trapper classification project. Connect with the *Trapper URL*, your
  *Username* and *Password*; then choose the *Research project*, the *Classification project* and, optionally, one
  *Deployment*. **Include events** (on by default) also generates the event-level observations, and needs the sequences of the
  project to have been generated.
- **Agouti Project**: fetch the export of an Agouti project. Give the *Agouti API URL* and the *API key* (the saved key is
  reused if you leave it blank), press **Connect** and choose the *Project*. The whole project is exported, because Agouti's
  exports cannot be limited to a deployment; preparing it may take minutes or hours, and if you close the app the same export is
  picked up when you resume.

A package from a folder, a zip or an address goes through three parts, the same as for an
[AI Dataset](guide-web-yolo.md#2-select-the-dataset-and-check-it): select the package, choose the checks, and read the results.
A package fetched from Trapper or Agouti goes straight on to the metadata, without the checks.

### 2.1 Select the package

Give the package in the dashed box: **Select folder** for a folder, **Select file** for a zip, or give the address of a zip under
*Import from a direct URL* and press **Import**. The package is read as soon as it is chosen. It needs `datapackage.json` and its
three tables (`deployments.csv`, `media.csv` and `observations.csv`), in the folder or at the root of the zip (or inside the only
folder the zip holds); the images are not copied, they stay where `media.csv` says they are. An address must serve the zip
itself, not a web page, and it is validated against the official schema on the way in; the same address can then be reused as
GBIF's archive URL, since it is already confirmed public.

If the package is not valid, the reason is shown in red under the field. When it is read, the message *Package read. Go on to
describe it.* appears and **Continue** is enabled.

![A folder read as a valid package](img/web/camtrapdp-source-local.png)

!!! note "The source is never modified"
    Your package is never modified: a folder or a zip is copied into the session (the four tables; the images stay where they
    are) and everything is done on that copy. See [the original is never changed](product-camtrapdp.md#the-original-is-never-changed).

### 2.2 Choose the checks

Ten checks look over the package before you describe it, and say where it contradicts itself or would not be accepted by
GBIF. For each one you choose how strict it is, as for an AI Dataset:

- **Skip** does not run the check. It is the default of the two that ask the network, which are slow.
- **Warn** shows the problems and lets you go on.
- **Must pass** does not let you continue while the check fails. It is the default of the checks that find an identifier given
  twice, a deployment or a media that is referred to and does not exist, and images with no license.

What each check means, and which ones are the default of which level, is in
[Validation](product-camtrapdp.md#4-validation). The checks that ask the network take a sample of the addresses of the images
(20 by default) and look that each answers with an image or a video.

![Choosing the checks](img/web/camtrapdp-source-checks.png)

### 2.3 Results

**Run checks** runs the ones that are not skipped, and the results appear in a table with how each one went and, for a failed
one, how many kinds of problem it found. Open a failed one to see what fails and where. A failed check set to **Must pass** is
shown in red and blocks **Continue**; one set to **Warn** is shown in amber and does not. In the example, the images are
referred to by a path on this computer and not by a public address; since that check only warns, you can go on, but GBIF would
not be able to show them. **Run again** repeats the checks after you correct the source.

![The results of the checks](img/web/camtrapdp-source-results.png)

## 3. Describe the package

The **Metadata** step has up to three numbered parts, one after the other.

### 3.1 What are you publishing?

The first part asks two things. **Upload images to a public repository?** *No* leaves `media.csv`'s `filePath` as it is. *Yes*
downloads every public image and uploads it to an S3-compatible bucket (one of the *images* remotes saved in
[Settings → S3](guide-web.md#settings)) before anything is published, so every repository published afterwards links to those images
instead of re-hosting them; this happens when you press **Continue**, and the option **Dry run** shows the name each image
would get without uploading anything.

Then it asks whether this is a **new dataset** or a **new version of an existing dataset**.

![Images to a public repository, and new or new version](img/web/camtrapdp-metadata-kind.png)

For a **new version**, a second part, **Find the previous publication**, asks for the previous publication:

1. Choose the repository where it was published (Hugging Face Hub, Zenodo, B2SHARE or GBIF).
2. Type the identifier of the previous publication (a record id, its address or its DOI), or pick it from what you already
   published there (**List what I published here**, using the saved credentials, in the Sandbox or in Production).

    ![Listing what was published in a repository](img/web/camtrapdp-previous-list.png)

3. Press **Find previous publication**. The wizard finds the rest through the links the earlier publish left between the
   repositories, always picking each record's latest version.

    ![The previous publication, found](img/web/camtrapdp-previous-found.png)

It then suggests the next version number and refuses one that is not newer than the last published one. The forms of the
repositories are pre-filled with the records to create the new version from: the same Hugging Face Hub repository, the Zenodo or
B2SHARE record, and the GBIF dataset to update (GBIF datasets have no versions of their own). For a **new dataset** there is
nothing to look for, those fields are hidden, and the Hugging Face Hub form warns if the repository you type already exists.

### 3.2 Review the metadata

The last part shows the fields of the package's own `datapackage.json` (see [its fields](product-camtrapdp.md#31-the-datapackagejson-file)):
the *Name*, *Title*, *Description* (Markdown; a WildINTEL attribution paragraph is always appended), *Homepage* and *Version*.
Below them, **Contributors**: the *Publisher* and the *Rights holder* are always present and are chosen from the organizations
configured for the app (`[[PRODUCT.organizations]]` in `settings.toml`;
an organization that the source names and that is not in the list is flagged, and a default one is used unless you choose another), and for everyone else the role can be changed here and, for those who are authors (role `contributor` or `principalInvestigator`), the *given names* and the *family names*: both are needed, and with them the author is a person in `CITATION.cff` and in the records, and not an entity (see [the authors](product-camtrapdp.md#32-the-fields-the-app-reads)). Two optional checkboxes close the form,
both described in [Preprocessing](product-camtrapdp.md#33-preprocessing):

- **Anonymize deployment coordinates**, which rounds every deployment's latitude and longitude before publishing;
- **Randomize media IDs**, which replaces every `mediaID` that is not already a UUID.

![Reviewing the metadata of the package](img/web/camtrapdp-review-metadata.png)

## 4. Confirm the package

The **Package** step says *Package ready* with the folder where the working copy lives (**Open folder** opens it), and a summary
card with the title, description, version, license, authors and home page. If the package is missing something required (title,
description, version, license, authors), a form asks for exactly that before you go on.

![The package, ready](img/web/camtrapdp-package.png)

## 5. Choose where to publish and in what order

The **Publish** step shows all its steps on one page, one under the other: *Where do you want to publish it?*, *In what order?*, *Set the settings*, *Review and publish* and *Publish*. The one you are on is open; the ones before it are summarised in a line, with a pencil to change them; and the ones after it wait, locked, until you get there. The first two are these:

**1. Where do you want to publish it?** One card per repository: **Hugging Face Hub**, **Zenodo**, **B2SHARE** and **GBIF**. GBIF
is **mandatory** (marked *Required*): it is selected from the start and cannot be deselected, so a Camtrap DP always ends up
registered with GBIF; the other three are optional, in any combination.

![Choosing the repositories](img/web/camtrapdp-publish-repos.png)

**2. In what order?** The first repository publishes your package as it is; each next one continues from what the one before it
produced, for example with the DOI that Zenodo has just created. Reorder them with the arrows or by dragging. When Hugging Face
Hub and GBIF are the only two selected, the order is fixed (Hugging Face Hub first, then GBIF) and there is nothing to reorder,
because GBIF's archive URL is derived from where Hugging Face Hub ends up.

![Choosing the order](img/web/camtrapdp-publish-order.png)

## 6. Set the settings

**Set the settings** has one numbered panel per repository, in the order you chose. The usual choices are already filled in:
change only what you need. Each panel shows a one-line summary of what it will do, or *Not reviewed yet*; open it, review its
form and press **Continue**. Each repository's form is described field by field in its own page:
[Hugging Face Hub](guide-web-hfh.md), [GBIF](guide-web-gbif.md), [Zenodo](guide-web-zenodo.md) and
[B2SHARE](guide-web-b2share.md). A few things that are specific to Camtrap DP:

- **What gets uploaded** (Hugging Face Hub, Zenodo, B2SHARE). *Self-contained* downloads the images and bundles them in the
  record; *Link* stores links to where the images already live. See [Publishing modes](publishing-guide.md#publishing-modes).
  Zenodo and B2SHARE can also resize the images to fit the archive size limit.
- **What you get back when it finishes.** The *Prepared package* (the four tables with the changes made while preparing, plus the
  few files needed to sync a DOI later) or an *Unchanged copy*: the next repository starts from this.
- **GBIF's Archive URL.** The public address of the zip that GBIF downloads and crawls. When Hugging Face Hub publishes first in
  the same run it is fixed to Hugging Face Hub's own `camtrapdp-remote.zip`; **Validate archive** only makes sense for an address
  that already exists, so with Hugging Face Hub in the same run it would fail until the publication has finished.
  The record of Zenodo and B2SHARE is not assigned until they upload, so with them and no Hugging Face Hub the field is left
  unlocked: type an address you already know, or register GBIF in a later run (see [GBIF](guide-web-gbif.md)). To host the archive in a
  bucket of your own, see [Hosting the archive in your own bucket](guide-web-gbif.md#hosting-the-archive-in-your-own-bucket).

![The settings of Hugging Face Hub](img/web/camtrapdp-settings-hfh.png)

![The settings of GBIF](img/web/camtrapdp-settings-gbif.png)

![The settings of Zenodo](img/web/camtrapdp-settings-zenodo.png)

## 7. Review and publish

The fourth step, **Review and publish**, opens once every repository has been reviewed (the settings then close, summarised, with a
pencil to open them again). It says *Nothing is published until you press the button below*, and it has one thing to ask:

- **What to do.** Two choices: **Publish** (the default) and **Practice run**. A practice run goes through the whole process without
  publishing anything: nothing is uploaded or created, the DOIs are made up and no tokens or credentials are needed, and it leaves
  the generated files in a folder you can read.

Under the choice, a panel **What is going to be published** lists the product, its version, a small flow diagram of the repositories in order and, in a *You’ll get* row, what you end up with, repository by repository. The diagram starts at *Your package* and puts one box per repository. Over each arrow goes what is handed on to the next one: the package as the one before prepared it, or unchanged, depending on what you chose in its settings under *What you get back when it finishes*. The DOIs do not go along the line: when there is more than one repository, a note says that, before any of them is released, they cross their identifiers, so each one cites the DOIs of the others, and is uploaded again if its files changed. A note below it says what pressing the button does: for a real publication, that it creates the records and that a later change is a new version; for a practice run, that nothing is published.

The bar has **Back**, which reopens the settings, and the main button, which reads **Start publishing** (or **Start practice run**).
![Review and publish](img/web/camtrapdp-publish-ready.png)

## 8. Publishing

The fifth step, **Publish**, is a live view. A blue banner says it is working, and the tiles count the repositories published, working and waiting. Under them, one repository after another, in the order you chose, with the one running now and which one is next. You can
leave the page open and come back.

- **Stop** ends the run after the step that is running. What was already published stays published, and the repositories that
  had not started are not touched.
- **If one fails**, the error is shown with **Back** and **Retry failed repositories**, which runs again only those that did not
  finish.

GBIF has no upload of its own: it is registered with a single call to its Registry, using the archive URL of step 6 (see
[Publishing to GBIF](publishing-gbif.md#2-main-characteristics)). If it comes back with a DOI and Hugging Face Hub was in the
same run, the DOI is synced into Hugging Face Hub's `CITATION.cff` automatically.

![Publishing, repository by repository](img/web/camtrapdp-publishing.png)

## 9. When it is done

The fifth step ends with **All done!** (or **Practice run complete!** for a practice run), says when it finished and how long it took,
and lists **Where it is now**: for each repository its status (*Published*, or *Simulated*), its address with **Copy link** and
**Open in…** buttons, and its DOI. GBIF's entry also notes that its crawl, and so the occurrence records, can take a few hours to
catch up even though the dataset page is already live. It also shows **Your copy of the prepared package**, with an **Open folder**
button.

The screen ends with a **What next** panel that asks whether you want to publish something else: **Publish more** goes back to choosing repositories, and **Back to the start** returns to the first step.

![All done](img/web/camtrapdp-done.png)

**Add this DOI to a dataset published earlier** appears when a DOI was created and Hugging Face Hub did not take part in the same
run: it syncs the DOI into the `CITATION.cff` of a Hugging Face dataset that went online before this record existed (see
[Publishing to GBIF](publishing-gbif.md)). What you published stays listed under **Published** in the top bar, on this computer.

## References

- [Camtrap DP](product-camtrapdp.md) — the layout, the fields of `datapackage.json`, the preprocessing and what is published.
- [Camtrap DP standard](https://camtrap-dp.tdwg.org/) — the data model.
- [GBIF: camera trap data publishing guide](https://docs.gbif.org/camera-trap-guide/en/) — the public addresses of the media.
