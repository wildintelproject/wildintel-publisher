# Web App User Guide — Software Application

The `wildintel-publisher` web app makes it easy to publish a software application — a step-by-step wizard, screen by screen, with
no commands involved. See the [Publishing Guide](publishing-guide.md) for the concepts referenced along the way (locking, the
generic pipeline), and [Software Application](product-software.md) for what this product type actually is. Before starting, make
sure every repository account you plan to use is ready — see [Before you start](guide-web.md#before-you-start).

The wizard has five steps, shown in a bar at the top: **Product Type**, **Source**, **Metadata**, **Package** and **Publish**.
Nothing is published until the very last button of the last step.

---

## 1. Choose what to publish

On the wizard's first screen, pick **Software Application**.

![Choosing the Software Application product type](img/web/software-product-type.png)

## 2. Select the software and check it

The code already exists: the app does not produce it, it only reads it. You can give it as a folder or a zip file on this
computer, as the address of a zip, or as the address of a git repository (see [what it can be given as](product-software.md#1-what-is-a-software-application)).
A folder on this computer is read where it is; for an address, the app downloads or clones it into a folder of its own. This step
has three parts: select the software, choose the checks and read their results.

### 2.1 Select the software

Choose it in the dashed box with **Select folder** (a folder) or **Select file** (a zip), or type an address under *Import from a URL*
and press **Import**. The app tells what the address is from the address itself: one that ends in `.zip` is downloaded as a zip, and
any other one (`https://github.com/user/repo`, `git@host:path`…) is cloned. The window that opens is the one of your system; where
this computer cannot open it, the app shows its own list of folders. Dropping a folder on the box is not possible, because a browser
does not tell where on the disk it was.

!!! note "The source is never modified"
    Your folder, your zip and your repository are never modified: the app works on a copy, or on its own clone. What you write in the
    next steps is saved in the metadata of this publication, not in the source. If the address of a repository has a user and a
    token in it, they are removed before anything is written.

The app reads the source as soon as it is chosen: it needs `CITATION.cff` at the root (a zip may hold it inside its only folder). If
the clone or the download fails, or there is no `CITATION.cff`, the reason is shown in red under the box.

![Selecting the software](img/web/software-source.png)

### 2.2 Choose the checks

Three checks over the code, each one set to **Skip**, **Warn** or **Must pass** (see
[Source checks](product-software.md#source-checks) for what each one looks at). All of them start as in the table; change any of
them before running the checks.

| Check | Default |
|---|---|
| The version has a git tag | Must pass |
| The code has a LICENSE file | Warn |
| CITATION.cff says where the repository is | Warn |

A folder or a zip with no git history has no tag, so the first one passes for it: its snapshot is taken as the code of the version in
its `CITATION.cff`.

![Choosing the checks](img/web/software-source-checks.png)

### 2.3 Results

How each check went, with what failed it. **Continue** goes on to the next step.

![The results of the checks](img/web/software-source-results.png)

## 3. Is it new or a new version?

The **Metadata** step asks whether this is a brand new publication or a new version of one already published. The cards say
*dataset* because they are the same for every product type: for a software they mean a new software or a new version of one.

![New or new version](img/web/software-metadata-kind.png)

For a **new version**, the same screen asks for the previous publication:

1. Choose the repository where it was published (Zenodo or B2SHARE).
2. Type the identifier of the previous publication (a record id, its address or its DOI), or pick it from what you already
   published there (**List what I published here**, using the saved credentials, in the Sandbox or in Production).

    ![Listing what was published in a repository](img/web/software-previous-list.png)

3. Press **Find previous publication**. The wizard finds the rest through the links the earlier publish left between the
   repositories, always picking each record's latest version.

    ![The previous publication, found](img/web/software-previous-found.png)

It then suggests the next version number and refuses one that is not newer than the last published one; the Zenodo and B2SHARE
forms are pre-filled with the record to create the new version from. For a **new software** there is nothing to look for:
**Continue** goes straight on, and the forms hide the fields about a previous publication.

## 4. Confirm the package and describe the software

The **Package** step shows *Package ready* with the folder the app works in (**Open folder** opens it). Then it shows a
summary card with the title, version, license, authors and home page that the app read from `CITATION.cff` (see
[its keys](product-software.md#31-the-citationcff-file)). If something required (title, description, version, license, authors)
is missing, a form asks for exactly that.

When the source has git history, before this screen is drawn the wizard has already tried to switch the clone to the git tag with the name of the `version` of
`CITATION.cff` (`1.2.0`, then `v1.2.0`), so that what is published matches the cited release rather than whatever commit was at
the tip of the default branch. The result is shown under the card: a green *Checked out tag …* if one matched, or a red message
if none did. A software application is published **only at the tag of its version**, so without one the **Next** button stays
disabled: tag the release in the repository, change the version of `CITATION.cff` if it is wrong, and read the repository again
(see [the git tag](product-software.md#the-git-tag)). A folder or a zip with no git history has no tag to look for: the card says
*This code has no git history*, that it is taken as the code of the version in its `CITATION.cff`, and the step does not stop.

Below it, **Describe the software** is an editor in three tabs. The open tab is joined to its panel and says where you are; each
tab shows a tick when what it requires is there, or how many fields are filled. Each field is explained, with its example, in
[the fields of `software.yaml`](product-software.md#33-the-softwareyaml-file).

![The package and the first tab of the description](img/web/software-package.png)

1. **Overview & Core:** the title, the description and the license (required), the repository, the home page, the documentation
   and the issue tracker, the language and the keywords. *Technical details* holds the programming languages, operating
   systems, development status, requirements, runtime platform, category, hardware, build instructions and continuous
   integration. *Install, use and contribute* holds the installation, a minimal example, how to contribute and report errors, and
   the release notes. The version is not edited here: it comes from `CITATION.cff` and is tied to the git tag.
2. **Credits & Rights:** the authors (each with its given names and its family names, both needed, and the ROR of the affiliation and the ORCID; an author given as a single name stays as it is, with a note that says how to split it), the contact and the contributors with their
   DataCite role.

    ![Credits & Rights](img/web/software-describe-credits.png)

3. **Funding & Related works:** the grants, the references and the related works with their DataCite relation.

    ![Funding & Related works](img/web/software-describe-related.png)

**Save the metadata** writes what you typed to the metadata of this publication, and **Next** goes on to the repositories. To keep
what you wrote for the next time, add a [`software.yaml`](product-software.md#33-the-softwareyaml-file) to the repository.

## 5. Choose where to publish and in what order

The **Publish** step starts with a collapsed panel, **How complete the description is**, which says how much of the description is
there at the three levels and what is missing (see [How complete is the
description](publishing-guide.md#how-complete-is-the-description)). Then come two parts, one after the other.

**1. Where do you want to publish it?** One card per repository. **Zenodo** is mandatory: it is selected from the start and cannot
be deselected, because its DOI is always the one used to cite the software. **B2SHARE (EUDAT)** is optional alongside it. Hugging
Face Hub and GBIF are shown greyed out: a software application has no media or biodiversity content, so neither is a fit for it
(see [Where it can be published](product-software.md#6-where-it-can-be-published)). **Continue** goes on to the publish order.

![Choosing the repositories](img/web/software-publish-repos.png)

**2. In what order?** The first repository publishes your software as it is; the next one continues from what the one before it
produced, for example with the DOI that Zenodo has just created. Reorder them by dragging or with the arrows.

![Choosing the order](img/web/software-publish-order.png)

## 6. Set the settings

The third step, **Set the settings**, has one numbered panel per repository, in the order you chose. The usual choices are already
filled in: change only what you need. Each panel shows a one-line summary of what it will do, or *Not reviewed yet*; open it,
review its form and confirm. Each repository has its own form, described field by field, with a screenshot, in its own page:
[Zenodo](guide-web-zenodo.md) and [B2SHARE](guide-web-b2share.md).

For a software application, the **What gets uploaded** section reads differently from the pages of those repositories, which were
written for Camtrap DP. It offers two choices:

- **Self-contained** — bundles the whole repository, at the version cited in `CITATION.cff`, into a single zip (`software.zip`).
- **Reference only** — the generated `README.md`, `CITATION.cff`, `LICENSE`, `codemeta.json` and checksums are uploaded, citing the
  GitHub repository directly: the source code itself is not copied there. It is the same as `--no-self-contained` on the command line.

![Checking the settings of each repository](img/web/software-publish-settings.png)

## 7. Review and publish

The fourth step, **Review and publish**, opens once every repository has been reviewed (the settings then close, summarised, with a
pencil to open them again). It says *Nothing is published until you press the button below*, and it has one thing to ask:

- **What to do.** Two choices: **Publish** (the default) and **Practice run**. A practice run goes through the whole process without
  publishing anything: nothing is uploaded or created, the DOIs are made up and no tokens are needed, and it leaves the generated files
  in a folder you can read.

Under the choice, a panel **What is going to be published** lists the product, its version, a small flow diagram of the repositories in order and, in a *You’ll get* row, what you end up with, repository by repository. The diagram starts at *Your package* and puts one box per repository. Over each arrow goes what is handed on to the next one: the package as the one before prepared it, or unchanged, depending on what you chose in its settings under *What you get back when it finishes*. The DOIs do not go along the line: when there is more than one repository, a note says that, before any of them is released, they cross their identifiers, so each one cites the DOIs of the others, and is uploaded again if its files changed. A note below it says what pressing the button does: for a real publication, that it creates the records and that a later change is a new version; for a practice run, that nothing is published.

The bar has **Back**, which reopens the settings, and the main button, which reads **Start publishing** (or **Start practice run**).

![Review and publish](img/web/software-publish-ready.png)

## 8. Publishing

The fifth step, **Publish**, is a live view. A blue banner says it is working, and the tiles count the repositories published, working and waiting. Under them, one repository after another, in the order you chose, with the one running now ("Publishing to Zenodo (1 of
2)") and which one is next, or that it is the last. Each repository goes through its steps with their own progress. You can leave
the page open and come back.

- **Stop** ends the run after the step that is running. What was already published stays published, and the repositories that
  had not started are not touched.
- **If one fails**, the error is shown with two buttons: **Back**, and **Retry failed repositories**, which runs again only
  those that did not finish.

![Publishing, repository by repository](img/web/software-publishing.png)

## 9. When it is done

The fifth step ends with **All done!** (or **Practice run complete!** for a practice run), says when it finished and how long it took, and
lists **Where it is now**: for each repository, its status (*Published*, or *Simulated*), its address with **Copy link** and
**Open in…** buttons, and its DOI or PID. If B2SHARE is still waiting for its moderators, that is shown too: its final PID is
known only once they approve the submission, which happens outside the wizard. It also shows **Your copy of the prepared
package**, with an **Open folder** button.

The screen ends with a **What next** panel that asks whether you want to publish something else: **Publish more** goes back to choosing repositories, and **Back to the start** returns to the first step.

![All done](img/web/software-done.png)

There is no *Add this DOI to a dataset published earlier* section: it only appears when a product also publishes to Hugging
Face Hub, and a software application never does. What you published stays listed under **Published** in the top bar, on this
computer.

## References

- [Software Application](product-software.md) — the layout, the keys of `CITATION.cff` and `software.yaml`, and what is published.
- [Citation File Format](https://citation-file-format.github.io/) — the file the description is read from.
- [Zenodo: software and GitHub](https://help.zenodo.org/docs/github/) — a record per release, with the code archived.
