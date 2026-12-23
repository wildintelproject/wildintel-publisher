# Web App User Guide

`wildintel-publisher` provides a web app that installs on your computer to make the
publishing process easier — a step-by-step wizard that walks through publishing each
product type to every repository, screen by screen, with no commands involved. See the
[Publishing Guide](publishing-guide.md) for the concepts referenced along the way (media
modes, locking, the generic pipeline), and each repository's own "What can I publish
here?" page for exactly what ends up stored.

For the same walkthrough using the command line instead, see the
[CLI User Guide](guide-cli.md).

---

## Getting the web app

The app is available for Windows, macOS, and Linux. Follow these steps:

1. Go to the [Releases page](https://github.com/wildintelproject/wildintel-publisher/releases)
   and pick the latest stable release (or the `web-dev` pre-release for the latest
   development build).

   ![The GitHub Releases page](img/web/github-releases.png)

2. Download the asset for your OS:
   - **Linux**: `wildintel-publisher-web-X.Y.Z-linux-x86_64`
   - **macOS** (Apple Silicon): `wildintel-publisher-web-X.Y.Z-macos-arm64`
   - **Windows**: `wildintel-publisher-web-X.Y.Z-windows-x64.exe`
3. Run it.

   Linux/macOS — make it executable first:

   <div class="termy">

   ```console
   $ chmod +x wildintel-publisher-web-X.Y.Z-linux-x86_64
   $ ./wildintel-publisher-web-X.Y.Z-linux-x86_64
   // Starts a local server and opens your default browser automatically
   ```

   </div>

   Windows — run it from a terminal (or double-click):
   ```powershell
   .\wildintel-publisher-web-X.Y.Z-windows-x64.exe
   ```

!!! tip "Windows installer"
    The release also has `wildintel-publisher-installer-X.Y.Z-windows-x64.exe`, a wizard that installs the app for your user
    (in `%LOCALAPPDATA%\Programs\WildINTEL Publisher`, with no administrator rights), adds it to the Start menu, can add a
    desktop shortcut, and can be uninstalled from "Installed apps". The portable `.exe` above is still published.

!!! tip "Debian, Ubuntu, Fedora, RHEL"
    The release also has a package for the package manager, `wildintel-publisher_X.Y.Z_amd64.deb` and
    `wildintel-publisher-X.Y.Z-1.x86_64.rpm`. Installing it puts the app in `/opt/wildintel-publisher`, the command
    `wildintel-publisher` in the path (with no arguments it is the web app; with any, the command line, such as
    `wildintel-publisher trapper --help`) and an entry in the applications menu. The package manager also updates and
    removes it:

    ```console
    $ sudo apt install ./wildintel-publisher_X.Y.Z_amd64.deb
    $ sudo dnf install ./wildintel-publisher-X.Y.Z-1.x86_64.rpm
    ```

It starts a local server and opens your default browser automatically (falling back to
the next free port if its default one is busy) — no separate step needed.

!!! note "Only the browser the app opens"
    Each time it starts, the app makes a new access token and opens the browser with it, so only that browser can use
    it. If you close it, open the address the app printed in its terminal, or start the app again: a bookmark of an
    earlier run does not work.

If everything went well, a screen similar to the following should appear:

![The welcome screen](img/web/welcome.png)

---

## Before you start

Before you can publish anything, the repositories you plan to use need a correctly
configured, working account — the wizard's own configuration forms (step 5 of each
walkthrough) are where you enter tokens/IDs, so there's no separate config-file setup
step, but you do need each account itself ready beforehand. To see exactly what's needed
for a given repository (access tokens, IDs, and anything else its form will ask for),
click through to its page:

- [Hugging Face Hub](guide-web-hfh.md)
- [Zenodo](guide-web-zenodo.md)
- [B2SHARE](guide-web-b2share.md)
- [GBIF](guide-web-gbif.md)

If you've already saved any tokens via the CLI's `config set` commands, the wizard
pre-fills its forms with those same saved values.

---

## Reports

Every time the checks of an AI dataset are run (see its **Select the folder** step) and every time a
publication ends — successfully or not — the app keeps a **report** of it: what was checked,
what passed, what failed and why, and where each repository ended up (URL, DOI or PID).

They are listed in **Settings › Reports**, where you can open one, download it as CSV (to open
it in a spreadsheet) or JSON (it has everything), or delete the ones you no longer need.

Reports are kept in a `reports` folder inside the app's documents folder. To keep them somewhere
else, set **Settings › General › Reports folder** (an absolute path, or one starting with `~`);
**Use the default** goes back to the original. Reports already made stay where they are: move
them by hand if you want them in the new folder.

### Sessions

A publication in progress keeps what it needs in a **session** folder, so one that is interrupted
can be resumed. A session takes very little until you publish; then it holds a copy of what is being
uploaded — for a dataset with images, as much as the images take — and it is deleted when the
publication finishes. Set **Settings › General › Sessions folder** to keep sessions on a disk with
room; sessions already started stay where they are.

---

## Published products and new versions

Every publication that is not a dry run is kept in a list on this computer: open it with
**Published** in the top bar. Each entry says where the product was read from, what you changed in
it, how much it held and where each version was published (with its DOI or PID). Publications made
to a sandbox are marked and listed apart from the real ones. Passwords, tokens and keys are never
kept, and neither is a copy of the data.

**Publish a new version** starts the wizard from an entry:

1. The same source is read again (a Trapper password left blank uses the saved one). If it has
   moved, choose a different one.
2. The previous publication is looked up and the same preprocessing options and repositories are
   preselected.
3. What you changed last time is put over what the source says now. If the source has changed one
   of those fields too, yours is kept and a notice offers the source's.
4. Before publishing, the number of items is shown beside the previous one. Equal numbers do not
   mean nothing changed: it is you who decides whether a new version is worth publishing.

### Repeat

An AI dataset published with the assistant also has **Repeat**: a new version published the way the
last one was, shown as a flow of steps. It reads the folder, runs the same checks, finds the last
version, puts your changes over `data.yaml` and proposes the next version. Nothing is published until
you confirm, and you can try it first with a dry run.

It stops where it needs you: the folder is gone, a check that must pass fails, the source changed a
field you had edited, the version is not newer, or an earlier record cannot be found. A token that is
not saved is asked when you confirm. If the publication is interrupted, resume it from the unfinished
sessions.

For now only AI datasets can be repeated, and only once they have been published with this version
of the app. A zip file or an address is read again; if the new one is called otherwise, say so in the
flow.

**Add something published before** adds a publication made without the list, from its DOI, address
or identifier. Where it was read from is not known, so you choose the source for the next version.

**Remove from the list** forgets the entry only; what was published stays published. The list is
the `publications` folder beside your settings file. Publications made with the command line are
not added to it.

## Settings

**Settings** groups what you configure: **General**, **Sources** (tabs Trapper and Agouti), **Products**, **Repositories**,
**S3 image hosting** and **Entities** (tabs Organizations and Authors).

In **Sources**, Trapper and Agouti each have a **Use** switch, and a dot on their tab says which is used. A source that is turned
off is not offered in the wizard; what was set up for it is kept. In **Products**, each product (Camtrap DP, AI Dataset, Software
Application, AI Model, Image Gallery) has a switch too: the wizard offers only the products that are on, the ones that are on can be set
up (for now only Camtrap DP has settings), and at least one must stay on. Everything is on at first. They are saved as `TRAPPER.enabled`,
`AGOUTI.enabled` and `PRODUCT.enabled_products` in `settings.toml`.

The **Mode** card of **General** chooses what the app shows. **Normal** (the default) keeps to what most people need.
**Expert** also shows the advanced options: the log level and the log file, the parallel downloads and retries of Trapper,
the transfers to S3, and the sections **Reports**, **Config** and **Backups**. It applies once saved. The file
`settings.toml` keeps it as `GENERAL.mode`, `"normal"` or `"expert"`.

## Backups

**Settings › Backups** *(expert)* keeps what the app knows, or moves it to another computer.

A backup is a `.zip` with your configs and the list of published products, and the reports if you ask
for them. It never holds passwords, tokens, images, packages or unfinished sessions, nor the reports
and sessions folders of the settings. The list keeps the path of a source that is a folder, and the
reports name folders and files, so treat the file as yours.

To restore, choose the file: you see what it holds and what is already here. What is missing is added;
what is here is replaced only if you tick it, and your passwords, tokens and folders are kept either
way. The whole file is checked first, and if restoring stops half way it is undone. A backup made by a
newer version of the app is refused.

If a product was read from a folder that does not exist on this computer, you are told: choose a
different source when you publish its next version.

Restoring does not synchronise two computers: it copies what the backup held when it was made.

## Fetching from Agouti

Pick **Agouti Project** as the source, give an API key (ask Agouti's support for one) and choose a project. The app asks
Agouti for its Camtrap DP export, waits for it — it may take minutes or hours — and downloads it. The whole project is
exported: unlike Trapper, a single deployment cannot be chosen. The key is saved after a connection that works; it can
also be given in the `AGOUTI_API_KEY` environment variable.

## Select what you want to publish

On the wizard's first screen, pick what you want to publish. Currently we can publish:

- **[Camtrap DP](guide-web-camtrapdp.md)** — a camera-trap package, fetched from a
  Trapper classification project, from an Agouti project (see below), from a public URL or
  already available locally.
- **[AI Dataset](guide-web-yolo.md)** — a local dataset in YOLO training format.
- **[Software Application](guide-web-software.md)** — a git repository.
- **[AI Model](guide-web-ai-model.md)** — a trained model, from a folder, a zip or the address of a zip.
- **EBV** *(coming soon)* — Essential Biodiversity Variables derived from the project
  data.
- **[Image Gallery](guide-web-image-gallery.md)** — images from a folder, a zip or the address of a zip.

Each of the first three links above walks through the wizard for that product, screen by
screen, with screenshots — the rest are shown on this screen but aren't selectable yet.
