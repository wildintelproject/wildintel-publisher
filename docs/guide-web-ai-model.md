# Web App User Guide — AI Model

The `wildintel-publisher` web app makes it easy to publish an AI Model (its weights and the description of what it does) —
a step-by-step wizard, screen by screen, with no commands involved. See the [Publishing Guide](publishing-guide.md) for the
concepts referenced along the way (locking, the generic pipeline). Before starting, make sure every repository account you
plan to use is ready — see [Before you start](guide-web.md#before-you-start).

The wizard has four steps, shown in a bar at the top: **Product Type**, **Source**, **Metadata** and **Publish**. Nothing is
published until the very last button of the last step.

---

## 1. Choose what to publish

On the wizard's first screen, pick **AI Model**.

![Choosing the AI Model product type](img/web/model-product-type.png)

## 2. Select the model and check it

The model already exists: the app does not train it, it only reads it. This step has three parts, the same as for an
[AI Dataset](guide-web-yolo.md#2-select-the-dataset-and-check-it): select the model, choose the checks, and read the results.

### 2.1 Select the model

You can give the model as a folder or a zip file on this computer, or as the address of a zip (see
[the layout it must have](product-ai-model.md#2-raw-model-layout)). A folder on this computer is read where it is; for an
address, the app downloads the zip into a folder of its own, and refuses an address that carries a user and a password.

Choose the model in the dashed box with **Select folder** or **Select file** (a zip), or give the address of a zip under
*Import from a direct URL* and press **Import**; it is read as soon as it is chosen. The app looks for the weights in `weights/`; `model.yaml` and `additional_info/` are optional, and nothing else is
published. When it is read, the message *Model read. Go on to describe it.* appears and **Continue** is enabled.

!!! note "The source is never modified"
    Your original files are never modified: the app works on a copy of `model.yaml` and links the weights from where they
    are. What you write in the next step is saved to that copy, not to your folder.

![Selecting the model](img/web/model-source.png)

The same field takes a zip file, with the weights in `weights/` at its root or inside the only folder it holds:

![A zip file](img/web/model-source-zip.png)

and the address of a zip: a direct link that serves the zip itself, not a web page. The app downloads it into a folder of its
own, and it refuses an address with a user and a password in it.

![The address of a zip](img/web/model-source-address.png)

If what you give does not hold a model, the reason is shown in red under the field, and **Continue** stays disabled. A folder
with no files in `weights/` is the usual case:

![What is not a model](img/web/model-source-error.png)

### 2.2 Choose the checks

Two checks look over the folder, and say what the tool would otherwise only have said on the console when preparing the record.
For each one you choose how strict it is, as for an AI Dataset:

- **Skip** does not run the check.
- **Warn** shows the problems and lets you go on. It is the default of both, because the model can be published with them.
- **Must pass** does not let you continue while the check fails.

The checks are: the license of the model is the one of its `base_model` (a model trained from another may only be published
under terms its base allows; the tool cannot know them, so it only points at a difference), and everything in the folder is
published (only `model.yaml`, `weights/` and `additional_info/` are taken: anything else, such as source code, is left out and named).
What is wrong in itself, such as a `model.yaml` with a key that is not listed or a folder with no weights, is not a choice: it
stops the model when it is read. The weights are never opened, so there is nothing in them to check. See
[Validation](product-ai-model.md#4-validation).

![Choosing the checks](img/web/model-source-checks.png)

### 2.3 Results

**Run checks** runs the ones that are not skipped, and the results appear in a table with how each one went. Open a failed one to
see what fails it. A failed check set to **Must pass** is shown in red and blocks **Continue**; one set to **Warn** is shown in
amber and does not. In the example, both pass. **Run again** repeats the checks after you correct the source.

![The results of the checks](img/web/model-source-results.png)

There is no report to download for a model yet.

## 3. Describe the model

The metadata step has two parts, one after the other: **1. What are you publishing?** and **Describe your model**. For a new
version of a model there is one more in between, **Find the previous publication**. Each part stays locked until the one
before it is done; once it is, it shows a summary of what you answered and a pencil to change it. A row of chips above the
heading recalls what was chosen in the steps before.

### 3.1 Is it new or a new version?

The first part asks it with two cards: *New dataset* (a new record is created in each repository) and *New version of an
existing dataset* (the existing records are linked to their new versions). The cards say *dataset* because they are the same
for every product type; for a model they mean a new model or a new version of a model.

![New or new version](img/web/model-metadata-kind.png)

For a **new version** there is one more part, **Find the previous publication**:

1. Choose the repository where it was published (Hugging Face Hub, Zenodo or B2SHARE).
2. Type its identifier, or pick it from what you already published there (**List what I published here**, using the saved
   credentials).

    ![Listing what was published in a repository](img/web/model-previous-list.png)

3. Press **Find previous publication**. The wizard finds the rest through the links the earlier publish left between the
   repositories, always picking each record's latest version, and lists what it found with a *Found* badge.

    ![The previous publication, found in three repositories](img/web/model-previous-found.png)

It then suggests the next version number, and refuses one that is not newer than the last published one (the numbers are
compared as numbers, so `1.10` is newer than `1.9`; see [`version`](product-ai-model.md#version)). Every repository's form
is pre-filled: the same Hugging Face Hub repository, and the Zenodo or B2SHARE record to create the new version from.

For a **new model** there is nothing to look for: it goes straight on to the description. The repository forms hide the
fields about a previous publication, and the Hugging Face Hub form warns if the repository you type already exists.

### 3.2 Fill in the description

The last part, **Describe your model**, is a form in four sections, one shown at a time. Above it a note says that *your
changes are saved to a working copy* and the original folder is never changed. The list at the top says the state of each
section: a green tick when what it requires is there, *Required* while it is not, and *Optional* or the number of fields
filled in for the rest. Each field is explained, with its example, in [the fields of `model.yaml`](product-ai-model.md#32-the-fields).

1. **Overview & Core:** the weights found (their names and sizes, listed above the form and not editable), and then the
   [title](product-ai-model.md#title), [description](product-ai-model.md#description),
   [version](product-ai-model.md#version) and [license](product-ai-model.md#license) (an SPDX identifier, with suggestions as
   you type), the [task](product-ai-model.md#task), [architecture](product-ai-model.md#architecture),
   [framework](product-ai-model.md#framework), [input size](product-ai-model.md#input_size) and
   [parameters](product-ai-model.md#parameters), the [classes](product-ai-model.md#classes) (one per line, in the order of
   their numbers), the [metrics](product-ai-model.md#metrics) (one per line, as `name: value`), the
   [language](product-ai-model.md#language), the [keywords](product-ai-model.md#keywords), the
   [base model](product-ai-model.md#base_model) (name, address and license) and, under *The weights*, what their files do not
   say: the numerical precision, the FLOPs and the date they were generated.

    ![Overview & Core](img/web/model-describe-overview.png)

2. **Credits & Rights:** the [authors](product-ai-model.md#authors), each with its given names and its family names apart, an
   affiliation, an ORCID and the ROR of the affiliation (**+ Add an author** adds a row and **Remove** takes one out), and the
   [contact](product-ai-model.md#contact) (name and email). The name is written from the given and the family names (`Ana María
   López Pérez`), and the repositories and the citation use the two parts. An author that `model.yaml` gives as a single name
   is kept as it is until you fill in both fields, and the editor says so.

    ![Credits & Rights](img/web/model-describe-credits.png)

3. **Funding & Notes:** the [grants](product-ai-model.md#grants) (the DOI of the funder, the code of the grant, and the funder
   and the project, which are optional), the [training dataset](product-ai-model.md#training_dataset), the
   [link to the code](product-ai-model.md#code_url) and the [license of the code](product-ai-model.md#code_license), the
   [related publications](product-ai-model.md#related_publications) (a citation and a DOI each) and, under *Use and limits*, the
   [intended use](product-ai-model.md#intended_use), the [out-of-scope use](product-ai-model.md#out_of_scope), the
   [limitations](product-ai-model.md#limitations) and the [ethical considerations](product-ai-model.md#ethics).

    ![Funding & Notes](img/web/model-describe-funding.png)

4. **Documentation:** how it was trained ([`training`](product-ai-model.md#training)), how it was measured
   ([`evaluation`](product-ai-model.md#evaluation), with the results by class, one class per line), how an image goes in and
   what comes out ([`inference`](product-ai-model.md#inference), with an example of use) and what it takes to run it
   ([`usage`](product-ai-model.md#usage), with the dependencies one per line).

    ![Documentation](img/web/model-describe-documentation.png)

A field that is wrong is marked, with what is expected: a metric must be written as `name: value`, the training dataset must be
a DOI or a web address, the link to the code and the address of the base model must be web addresses, the contact email must
be an email, and each grant needs the DOI of its funder and its code. An author needs both its given names and its family
names, or neither of the two if `model.yaml` gives it as a single name.

![An author with only one of the two names](img/web/model-error-author.png)

![A link to the code that is not a web address](img/web/model-error-field.png)

The **Continue** button, at the bottom, leaves the step: it waits until what is required is there (a title, a description, a
version newer than the last published one, a license and at least one author with a name) and nothing is marked as wrong. It saves
the description to the working copy and goes straight on to choosing the repositories. **Back** returns to the part before it.

The editor does not show the publisher and the rights holder. If your `model.yaml` has them, they are kept as they are; to
add or change them, edit the file ([`publisher`](product-ai-model.md#publisher),
[`copyright_holders`](product-ai-model.md#copyright_holders)).

## 4. Choose where to publish and in what order

The last step, **Publish**, starts with two parts, one after the other.

**1. Where do you want to publish it?** One card per repository. **Zenodo** is mandatory here: it is selected from the start
and cannot be deselected, because its DOI is always the one used to cite the model. **Hugging Face Hub** and **B2SHARE
(EUDAT)** are optional alongside it. GBIF is not offered, because it is not a fit for this product type (see
[Publishing to GBIF](publishing-gbif.md#4-what-can-i-publish-here)). **Continue** goes on to the publish order.

![Choosing the repositories](img/web/model-publish-repos.png)

**2. In what order?** The first repository publishes your model as it is; each next one continues from what the one before it
produced, for example with the DOI that Zenodo has just created. Reorder them by dragging or with the arrows. With one
repository selected there is nothing to order. Publishing to Zenodo *before* Hugging Face Hub puts Zenodo's DOI in the Hugging
Face citation; publishing to Hugging Face Hub before Zenodo lets Zenodo's record link back to it.

![Choosing the order](img/web/model-publish-order.png)

The weights always travel together with `model.yaml`: there is no external repository for them to link to, so the forms do not
offer a Mirror/Link choice. Hugging Face Hub gets `model.yaml`, `weights/` and `additional_info/` as loose files, with the
documents in a `documentation/` folder; Zenodo and B2SHARE get them bundled in a single `ai_model.zip`, with the documents
beside it (see [what each stores](product-ai-model.md#6-where-it-can-be-published)).

## 5. Set the settings

The third step, **Set the settings**, has one numbered panel per repository, in the order you chose. The usual choices are already
filled in: change only what you need. Each panel shows a one-line summary of what it will do, or *Not reviewed yet*; open it,
review its form and confirm. **Back** returns to the panel before it, or to the publish order from the first one. A panel
says what gets uploaded (for Zenodo: *The whole model, in one zip. model.yaml, the weights and any additional information.
No source code.*) and what you get back when it finishes, which the next repository starts from. Each repository has its own
form, described field by field, with a screenshot, in its own page: [Hugging Face Hub](guide-web-hfh.md),
[Zenodo](guide-web-zenodo.md), [B2SHARE](guide-web-b2share.md).

![Checking the settings of each repository](img/web/model-publish-settings.png)

## 6. Review and publish

The fourth step, **Review and publish**, opens once every repository has been reviewed (the settings then close, summarised, with a
pencil to open them again). It says *Nothing is published until you press the button below*, and it has one thing to ask:

- **What to do.** Two choices: **Publish** (the default) and **Practice run**. A practice run goes through the whole process without
  publishing anything: nothing is uploaded or created, the DOIs are made up and no tokens are needed, and it leaves the generated files
  in a folder you can read.

Under the choice, a panel **What is going to be published** lists the product, its version, a small flow diagram of the repositories in order and, in a *You’ll get* row, what you end up with, repository by repository. The diagram starts at *Your package* and puts one box per repository. Over each arrow goes what is handed on to the next one: the package as the one before prepared it, or unchanged, depending on what you chose in its settings under *What you get back when it finishes*. The DOIs do not go along the line: when there is more than one repository, a note says that, before any of them is released, they cross their identifiers, so each one cites the DOIs of the others, and is uploaded again if its files changed. A note below it says what pressing the button does: for a real publication, that it creates the records and that a later change is a new version; for a practice run, that nothing is published.

The bar has **Back**, which reopens the settings, and the main button, which reads **Start publishing** (or **Start practice run**).

![Review and publish](img/web/model-publish-ready.png)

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

![Publishing, repository by repository](img/web/model-publishing.png)

## 8. When it is done

The fifth step ends with **All done!** (or **Practice run complete!** for a practice run), says when it finished and how long it
took, and lists **Where it is now**: for each repository, its status (*Published*, or *Simulated*), its address with **Copy
link** and **Open in…** buttons, and its DOI or PID. It also shows **Your copy of the prepared package**, with an **Open
folder** button.

The screen ends with a **What next** panel that asks whether you want to publish something else: **Publish more** goes back to choosing repositories, and **Back to the start** returns to the first step.

![All done](img/web/model-done.png)

If Zenodo and/or B2SHARE were published *without* Hugging Face Hub in the same run, a section **Add this DOI to a dataset
published earlier** (it says *dataset* for every product type) lets you put the DOI or PID into an already-published Hugging Face Hub export (see
[Zenodo](guide-web-zenodo.md#sync-doi-to-hugging-face-hub) and
[B2SHARE](guide-web-b2share.md#sync-piddoi-to-hugging-face-hub)). It is not available for a practice run, because it would
perform a real Hugging Face Hub upload.

What you published stays listed under **Published** in the top bar, on this computer.

## References

- [AI Model](product-ai-model.md) — the layout, the `model.yaml` keys and what is published.
- Hugging Face, [Model cards](https://huggingface.co/docs/hub/model-cards) — the description the wizard writes for the Hub.
- Hugging Face, [Digital Object Identifier (DOI)](https://huggingface.co/docs/hub/doi) — the Hub can generate a DOI for a repository on request.
