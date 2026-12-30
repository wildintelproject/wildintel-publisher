# Changelog

WildINTEL project provides up-to-date release notes for `wildintel-publisher` (CLI and web
app). This document contains information about recent changes, including new features, bug
fixes, and improvements. It is intended to help users and developers understand the
evolution of the project over time.

You can download the latest CLI/web app binaries from the
[releases page](https://github.com/wildintelproject/wildintel-publisher/releases).

To report a bug or request a new feature, please open an
[issue](https://github.com/wildintelproject/wildintel-publisher/issues).

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html). The CLI and
the web app are versioned and released independently — `vX.Y.Z` tags for the CLI, `web-vX.Y.Z`
tags for the web app — so released entries below are labelled `CLI` or `Web` accordingly.

## Upcoming release

### Added
- AI Dataset: an option, off by default, removes the GPS position from the published images; the originals are not changed.

### Security
- AI Dataset: a quoted `"path"` key of data.yaml was published, with the author's local folder. ([#388](https://github.com/wildintelproject/wildintel-publisher/issues/388))
- Camtrap DP: a media address with a user and a password was not told. ([#387](https://github.com/wildintelproject/wildintel-publisher/issues/387))
- Image Gallery: with the coordinates omitted or generalized, an image that could not be read was published without checking its position. ([#385](https://github.com/wildintelproject/wildintel-publisher/issues/385))
- Camtrap DP: an address with Trapper's `rt` token, or `access_token` and the like, was not recognised as carrying a token, so it could be published. ([#374](https://github.com/wildintelproject/wildintel-publisher/issues/374))
- Camtrap DP: a token inside a URL of `datapackage.json` was published, and Trapper's download token was written to the log. ([#372](https://github.com/wildintelproject/wildintel-publisher/issues/372))
- Camtrap DP: when every media was private, their observations were still published. ([#370](https://github.com/wildintelproject/wildintel-publisher/issues/370))
- Camtrap DP: with anonymised coordinates, the published images still carried the exact GPS position. ([#368](https://github.com/wildintelproject/wildintel-publisher/issues/368))
- Software: when `origin` was a folder of the author's computer, its path was published as the homepage and repository. ([#364](https://github.com/wildintelproject/wildintel-publisher/issues/364))
- AI Dataset: the `path` key of data.yaml published the folder of the author's computer; it is taken out of the published copy. ([#360](https://github.com/wildintelproject/wildintel-publisher/issues/360))
- AI Dataset: the GPS check passed with images it could not read, such as HEIC, which were published with whatever position they had. ([#358](https://github.com/wildintelproject/wildintel-publisher/issues/358))
- Software: the files inside a folder named like a secrets file, such as `.env/`, were published from a folder without git. ([#356](https://github.com/wildintelproject/wildintel-publisher/issues/356))
- AI Dataset, Image Gallery: a GPS position held in XMP was not detected in a dataset, and stayed in a TIFF after removing it. ([#346](https://github.com/wildintelproject/wildintel-publisher/issues/346))
- AI Model, Image Gallery, AI Dataset: a token inside a URL of the description files was published; publishing now stops. ([#344](https://github.com/wildintelproject/wildintel-publisher/issues/344))
- AI Model: hidden files under `weights/` and `additional_info/`, such as `.env`, were published; they are now left out. ([#342](https://github.com/wildintelproject/wildintel-publisher/issues/342))
- Image Gallery: an `images/` folder that was a link published the folder it pointed at; it is now refused. ([#340](https://github.com/wildintelproject/wildintel-publisher/issues/340))
- AI Dataset: a symbolic link could publish a file from outside the dataset; it is now refused. ([#338](https://github.com/wildintelproject/wildintel-publisher/issues/338))
- The settings files, which hold tokens and passwords, were readable by every user of the computer; they are now `0600`. ([#334](https://github.com/wildintelproject/wildintel-publisher/issues/334))
- Software: the token of a clone address showed in error messages and was kept in the session and `.git/config`; an address with a token in CITATION.cff or software.yaml was published. ([#326](https://github.com/wildintelproject/wildintel-publisher/issues/326))
- Software: a package held ignored and untracked files (such as `.env`) and followed links out of the source. Only tracked files are published from git; from a plain folder, files that usually hold secrets are left out. ([#320](https://github.com/wildintelproject/wildintel-publisher/issues/320))
- Image Gallery: a link among the images, or as `gallery.yaml` or `catalog.csv`, that points at something not published is refused; before, the file it points at was published ([#306](https://github.com/wildintelproject/wildintel-publisher/issues/306))
- Image Gallery: a publication is stopped if a position cannot be removed, or if the coordinates are declared omitted or generalized and the images still carry the exact ones ([#304](https://github.com/wildintelproject/wildintel-publisher/issues/304))
- Image Gallery: the GPS position of multi-picture JPEGs (MPO, usual in cameras and phones) is now removed; before, it was published with no warning. A position written in XMP is detected and removed ([#302](https://github.com/wildintelproject/wildintel-publisher/issues/302))
- AI Model: a link inside `weights/` or `additional_info/` that points at something that is not published is refused; before, the file it points at was published ([#282](https://github.com/wildintelproject/wildintel-publisher/issues/282))
- YOLO: the user and password of an address that is refused are no longer kept in the session.
- YOLO: hidden files and folders (`.env`, `.DS_Store`…) and the `__MACOSX` of a zip made on a Mac are no longer
  published.
- `media.csv` can no longer copy a file of this computer into the package, or write outside its folder.
- S3: only the images of the public rows are uploaded, not everything found in `images/`.
- `config get` masks tokens and passwords, as `config show` does, and the GBIF user is not kept in a session.
- Downloads from Zenodo and B2SHARE: names that are paths are refused and the token goes only to the repository.
- Web: the local API answers only to this computer's names (`Host`), so that another site cannot reach it by DNS
  rebinding, and takes what changes something only from the app's own pages (`Origin`).
- Web: the app makes a token each time it starts and opens the browser with it; the API then answers only that browser,
  as in wildintel-uploader. Open the app from its executable, or from the address it prints: a bookmark of an earlier run
  no longer works.

### Fixed
- A file removed from a product stayed in the output folder and was published again. Preparing with `--overwrite` now takes out what the export before wrote; what may be yours is moved to `.<folder>.export-set-aside`, not deleted. ([#386](https://github.com/wildintelproject/wildintel-publisher/issues/386))
- S3: two images with the same `fileName` were uploaded as one, and both rows pointed to it. ([#384](https://github.com/wildintelproject/wildintel-publisher/issues/384))
- AI Dataset and Software: a license that is not an SPDX identifier, such as `Apache 2.0`, was accepted. ([#378](https://github.com/wildintelproject/wildintel-publisher/issues/378))
- Zenodo and B2SHARE: a cut upload left a draft and retrying created another, and a draft cut while uploading again could be released half uploaded. ([#377](https://github.com/wildintelproject/wildintel-publisher/issues/377))
- Camtrap DP: packages of version 1.0 could not be loaded (`InvalidAnchor`). ([#379](https://github.com/wildintelproject/wildintel-publisher/issues/379))
- GBIF: the dataset registered in sandbox was taken for the production one when the output folder was the same. ([#376](https://github.com/wildintelproject/wildintel-publisher/issues/376))
- Camtrap DP: images with the same `fileName` overwrote each other, so only one was published and the others were lost without notice. ([#366](https://github.com/wildintelproject/wildintel-publisher/issues/366))
- Software: the check that the version has a tag was skipped for a git worktree. ([#362](https://github.com/wildintelproject/wildintel-publisher/issues/362))
- B2SHARE: a record waiting for a moderator was reported as published, and `sync-pid` wrote its DOI, which did not resolve yet, to Hugging Face. ([#354](https://github.com/wildintelproject/wildintel-publisher/issues/354))
- A GBIF DOI that could not be written to Hugging Face was not tried again when the run was resumed. ([#352](https://github.com/wildintelproject/wildintel-publisher/issues/352))
- A dry run wrote over the files and the record of a real publication in the output folder, marking it published; such a folder is now left as it is. ([#350](https://github.com/wildintelproject/wildintel-publisher/issues/350))
- Image Gallery, AI Dataset: removing the GPS position of a TIFF, WebP or PNG with several frames kept only the first one. ([#348](https://github.com/wildintelproject/wildintel-publisher/issues/348))
- Software: uncommitted changes of a git folder were published as the version of the tag; publishing now stops and lists them. ([#336](https://github.com/wildintelproject/wildintel-publisher/issues/336))
- Software: with a private repository, looking for the version tag could open a password dialog and hang. ([#332](https://github.com/wildintelproject/wildintel-publisher/issues/332))
- Software: the README left out release notes, build instructions, CI and issue tracker when no other technical field was given. ([#330](https://github.com/wildintelproject/wildintel-publisher/issues/330))
- Software: saving the metadata form dropped every contact but the first. ([#328](https://github.com/wildintelproject/wildintel-publisher/issues/328))
- Software: a release behind the tip of the branch failed the tag check; a branch named as the tag was packaged instead of it; a failed fetch of the tag was taken as no tag; a timed-out clone was reused. ([#324](https://github.com/wildintelproject/wildintel-publisher/issues/324))
- Software: `version: 1.10` was read as `1.1`, so another commit could be packaged; a file that is not UTF-8 is named. ([#322](https://github.com/wildintelproject/wildintel-publisher/issues/322))
- Image Gallery: the contact sheet shows the photographs upright ([#318](https://github.com/wildintelproject/wildintel-publisher/issues/318))
- The forms and the documentation of AI Model and Image Gallery say that the contact email is published inside `model.yaml` or `gallery.yaml` ([#316](https://github.com/wildintelproject/wildintel-publisher/issues/316))
- Image Gallery: when a folder with too many images is spread for Hugging Face Hub, `catalog.csv` names them where they are ([#314](https://github.com/wildintelproject/wildintel-publisher/issues/314))
- Image Gallery: the thumbnails are not counted as images; a row of `catalog.csv` with more fields than the header is told instead of cut ([#312](https://github.com/wildintelproject/wildintel-publisher/issues/312))
- Image Gallery: a gallery without title, description, license or authors is not prepared for publication ([#310](https://github.com/wildintelproject/wildintel-publisher/issues/310))
- An unquoted `version: 1.10` in `data.yaml`, `model.yaml` or `gallery.yaml` is no longer read as 1.1; a gallery license that is not an SPDX identifier is refused ([#308](https://github.com/wildintelproject/wildintel-publisher/issues/308))
- Hugging Face Hub: a token that is not valid is told when looking for a repository, instead of saying it is not there ([#300](https://github.com/wildintelproject/wildintel-publisher/issues/300))
- B2SHARE: the training dataset, the code, the related works, the references and the language are sent with the record ([#298](https://github.com/wildintelproject/wildintel-publisher/issues/298))
- B2SHARE: a reused draft receives the metadata of now, not only the files ([#296](https://github.com/wildintelproject/wildintel-publisher/issues/296))
- Zenodo and B2SHARE: files that are no longer in the output folder are removed from a reused draft or a new version, instead of being published ([#294](https://github.com/wildintelproject/wildintel-publisher/issues/294))
- Writing a DOI or PID in a Hugging Face model repository answers with its address, not with that of a dataset ([#292](https://github.com/wildintelproject/wildintel-publisher/issues/292))
- Hugging Face Hub: an error when looking for a repository or its versions is told, instead of being taken as there is none ([#290](https://github.com/wildintelproject/wildintel-publisher/issues/290))
- AI Model: a model without title, description, license or authors is not prepared for publication ([#288](https://github.com/wildintelproject/wildintel-publisher/issues/288))
- AI Model: a `model.yaml` that is not UTF-8 is named in the error ([#286](https://github.com/wildintelproject/wildintel-publisher/issues/286))
- AI Model: a license that is not written as an SPDX identifier (`Apache 2.0`) is refused; before, it made a broken link in the record ([#284](https://github.com/wildintelproject/wildintel-publisher/issues/284))
- Publishing: when the second upload, the one that writes the DOIs of the other repositories, fails, resuming does it again; before, the draft could be released without them ([#256](https://github.com/wildintelproject/wildintel-publisher/issues/256))
- Publishing: a run cut while handing the files to the next repository builds them again when resumed, instead of giving it half of them or the original input ([#276](https://github.com/wildintelproject/wildintel-publisher/issues/276))
- `CITATION.cff`: a secondary DOI is written as the bare DOI, as the format asks; records already published with the address are still read ([#266](https://github.com/wildintelproject/wildintel-publisher/issues/266))
- Previous version: a Zenodo DOI says whether it is from the sandbox or from production, so that the other one is not searched ([#268](https://github.com/wildintelproject/wildintel-publisher/issues/268))
- AI Dataset (NDJSON): two images that would share a label file are refused; before, one overwrote the labels of the other ([#257](https://github.com/wildintelproject/wildintel-publisher/issues/257))
- AI Dataset (NDJSON): a class number that is not whole is refused instead of being truncated ([#258](https://github.com/wildintelproject/wildintel-publisher/issues/258))
- AI Dataset: a documentation section of `data.yaml` that is left out because of an invalid value is told among the warnings ([#259](https://github.com/wildintelproject/wildintel-publisher/issues/259))
- AI Dataset: a `data.yaml` or label file that is not UTF-8 is named in the error ([#270](https://github.com/wildintelproject/wildintel-publisher/issues/270))
- AI Dataset: `data_dictionary.md` no longer speaks of `yolo.zip` on Hugging Face Hub, where the files are loose ([#272](https://github.com/wildintelproject/wildintel-publisher/issues/272))
- AI Dataset: an invalid ORCID or ROR is left out on its own, not with the other one, and an invalid ROR is told ([#274](https://github.com/wildintelproject/wildintel-publisher/issues/274))
- AI Dataset: the completeness panel has a list for it ([#278](https://github.com/wildintelproject/wildintel-publisher/issues/278))
- Camtrap DP: an author of the citation is a person, with its given and family names, when its contributor in `datapackage.json` carries `givenName` and `familyName` (the properties of Data Package v2), and the review of the metadata of the web app asks for them; before, every author was an entity in `CITATION.cff` and an organization in B2SHARE, because the title of a contributor is one text and it is not split by guessing ([#239](https://github.com/wildintelproject/wildintel-publisher/issues/239))
- B2SHARE: the resource type of the record is the one of the product (*Model* for an AI model, *Software* for a software application, *Dataset* for the rest), as Zenodo already sends it, and not *Dataset* for all ([#234](https://github.com/wildintelproject/wildintel-publisher/issues/234))
- Camtrap DP: the README no longer says that a package comes from Trapper when it does not (it names the `sources` of its `datapackage.json`, if it has them), lists the licenses of the `datapackage.json` other than the main one (the media often have their own), and the README of B2SHARE writes *Hugging Face Hub* ([#232](https://github.com/wildintelproject/wildintel-publisher/issues/232))
- Camtrap DP, found by an AI review of its documentation: the page lists the four sources (Agouti too), says that the preprocessing options are in the review of the metadata and apply to a copy, and what the license is; the pages of Zenodo and B2SHARE no longer show an internal constant ([#228](https://github.com/wildintelproject/wildintel-publisher/issues/228))
- Image Gallery, found by an AI review of its documentation: the README lists the grants of the gallery, as the page says; the pages say that the zip can hold `thumbnails/`, that a catalog row matching no image is only a warning, how YAML reads a version, what `taxon_id` is, that the Hub header names the gallery `pretty_name` and ignores the keywords, and that Zenodo is mandatory in the web app ([#224](https://github.com/wildintelproject/wildintel-publisher/issues/224))
- Software, found by an AI review of its documentation: `codemeta.json` writes `continuousIntegration` (the CodeMeta 3.0 term) instead of `contIntegration` (version 2), which is still read from a file the repository has; the README has one *Contributing* section and says *Grants of this software*; the *About this record* text lists the files that are really uploaded, and so does the *Reference only* choice of the wizard; the example `software.yaml` writes its author with given and family names, so it is a person in `CITATION.cff` and in B2SHARE ([#222](https://github.com/wildintelproject/wildintel-publisher/issues/222))
- AI Model and Image Gallery, found by an AI review of their documentation: the *About this record* text of the Zenodo and B2SHARE READMEs says that the documents sit beside the zip; the example `model.yaml` loads the weights it has (`weights/shapes.pt`) and writes its author with given and family names, so it is a person in `CITATION.cff` and in B2SHARE ([#226](https://github.com/wildintelproject/wildintel-publisher/issues/226))
- The completeness of a software no longer says that its git tag is missing right after `generate-metadata` has checked it out: the tag is only in `metadata.json`, which is now read for it ([#218](https://github.com/wildintelproject/wildintel-publisher/issues/218))
- Web: the working copy of an image gallery dropped the `catalog.csv` of the folder, so the web app ignored it; it is copied now, and a catalog that is not valid is refused when the folder is read (#184).
- Zenodo: the works a record cites are `References` (they were `IsReferencedBy`, the reverse); the Hugging Face copy of a model is `IsIdenticalTo` and of type model; the summary added to the description starts after a blank line.
- Zenodo and B2SHARE: `--hfh-repo-id` no longer defaults to the repository of the settings for a product that is not a Camtrap DP: an AI dataset record linked to a Hugging Face dataset that does not hold it (#149).
- A Zenodo sandbox record shows its own DOI prefix (`10.5072`), not the one of production that the sandbox reserves.
- The README of an AI Dataset thanks for fieldwork, collection and annotation only if the dataset declares them.

### Changed
- Image Gallery: the check that no image carries the GPS that its privacy says is not published must pass by default, like the one of the AI Dataset; it can be set to Warn or Skip ([#252](https://github.com/wildintelproject/wildintel-publisher/issues/252)).
- The panel of a repository on *Check the settings* has the style of a step of the wizard: its header is grey, with a line under it, while it is open ([#246](https://github.com/wildintelproject/wildintel-publisher/issues/246))
- Choosing where an AI Dataset, an AI Model or an Image Gallery comes from is a dashed box with **Select folder** and **Select file**, and under it a field to import a zip from a direct URL; what is chosen is read at once, and there is no **Read** button. A dropped folder is not accepted, because a browser does not tell where on the disk it is ([#241](https://github.com/wildintelproject/wildintel-publisher/issues/241))
- The source step of an AI Model has the same three steps as an AI Dataset, with its two warnings (the license of the base model, and what the folder holds that is not published) as the checks ([#241](https://github.com/wildintelproject/wildintel-publisher/issues/241))
- The source step of an Image Gallery has the same three steps as an AI Dataset: *Select the gallery*, *Choose the checks* (Skip, Warn or Must pass) and *Results*. Its eight warnings between the images, `catalog.csv` and `gallery.yaml` are the checks; a type without checks keeps its one screen. New `GET /api/product/source-checks` and `POST /api/product/run-source-checks` ([#241](https://github.com/wildintelproject/wildintel-publisher/issues/241))
- The steps *Choose the checks* and *Results* of the source of an AI Dataset are components of their own (`ChecksSteps`), so that the other products can have the same three steps; the AI Dataset behaves as before ([#241](https://github.com/wildintelproject/wildintel-publisher/issues/241))
- AI Dataset: the README shows the `limitations` of the dataset in its limitations section, before the general reminder (#201).
- Docs and templates of the AI Dataset, after an AI review: the Zenodo and B2SHARE README no longer says that only the archive makes up the record; the guides say what the record carries; Hugging Face Hub is no longer said to have no DOI (it can generate one on request); what `newer` means for a version; the checksums file and the default of each deep check are described; the web guide no longer says the dataset is not fetched (#201).
- Docs: the page of the AI Dataset says where the dataset's own `additional_info/` goes when there are loose files in the root too (#199).
- Docs: the web guide of the AI Dataset has a screenshot of every step of the wizard, 17 in all, taken from the real app by `npm run screenshots:yolo` (it starts the backend with a throwaway home folder and made-up tokens; nothing is sent). The old walk of the YOLO product was removed from `generate-screenshots.mjs`, which could no longer follow the wizard.
- Docs: the web guide of the AI Dataset follows the wizard as it is now: the four steps, the choice and order of repositories, the settings, the practice run, the live view with Stop and Retry, and the final screen.
- Docs: the AI Dataset page says which three layouts are read (Ultralytics, Roboflow, NDJSON), that the address of a zip can be given, describes `data.yaml` and every key the publisher adds one by one, and details what is published and where each file goes (#197). The introduction and the definition of a product no longer say where products come from.
- Software: a git tag for the version is required to publish. Without it `zenodo prepare` and `b2share prepare` refuse, saying which tags were looked for, the web app keeps **Next** disabled, and `release_tag` is a required check of `product completeness`. A tag the repository itself has now counts, not only one on its remote (#173).
- Web: the sections of the AI dataset, AI model and software metadata editors are tabs, the open one joined to its panel, instead of a list of rows (#171).
- The examples of AI Datasets are in `examples/ai_datasets`, one folder per format: `ultralytics` (what was `examples/yolo`), `roboflow`, and `ndjson` (an illustration: reading it is #130).
- **Settings** groups Trapper and Agouti under **Sources**, and organizations and authors under **Entities** (#119).
- Web: no route is a coroutine, as in the other WildINTEL apps; publications and downloads run on threads of their own.
- Inside, the app follows its ports and adapters architecture more strictly: two new modules (`files`, `updates`), the
  command line takes its services from the same container as the web app, and more rules are held by tests.
- Web: the errors of the API are problem details ([RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)), as in
  wildintel-uploader: every error is answered as `application/problem+json` with its kind (`type`, an entry of the new
  page *API errors*), a `title`, the `status`, the same `detail` as before and the address asked. A request that does
  not match its schema says which fields (`errors`), and what fails unforeseen says to look at the log.

### Added
- Camtrap DP: the source step takes a folder, a zip on this computer or the address of a zip in one box, and goes on with the three parts of the other products (select the package, choose the checks, read the results), with the checks of [#254](https://github.com/wildintelproject/wildintel-publisher/issues/254); Trapper and Agouti stay as they were.
- Camtrap DP: the checks before publishing are offered as the checks of the source step, with *Skip*, *Warn* and *Must pass* like the other products; the ones that ask the network start as *Skip* ([#254](https://github.com/wildintelproject/wildintel-publisher/issues/254)).
- Publish step: the repositories to choose from are laid out in four columns on a wide screen.
- Publish step: every step is on one page — the repositories, their order, their settings, a summary of what will be done and the publishing itself — and the summary, the progress and the result follow the style of wildintel-uploader: a choice between publishing and a practice run (no longer a switch), a *You’ll get:* line, a *Back* and a main button, tiles with the totals and a *What next* group; the steps are *Where do you want to publish it?*, *In what order?*, *Set the settings*, *Review and publish* (with a panel of what is going to be published and a flow diagram of the repositories) and *Publish* ([#250](https://github.com/wildintelproject/wildintel-publisher/issues/250)).
- Software: one box takes the source — a folder or a zip on this computer, the address of a zip or the address of a git repository,
  told from what is typed — with the same three steps as the AI Dataset (select, choose the checks, results) and three checks: a git tag
  for the version (Must pass), a LICENSE file and the `repository-code` of `CITATION.cff` (Warn). A folder or a zip with no git history has
  no tag: its snapshot is taken as the code of the version in its `CITATION.cff` and the record is published without one
  ([#248](https://github.com/wildintelproject/wildintel-publisher/issues/248)).
- The editors of an Image Gallery and of a Software Application ask for the given names and the family names of each author apart, as those of an AI Model and an AI Dataset do: a person is no longer an organization in B2SHARE and an entity in `CITATION.cff`; an author given as a single name is kept, with a note that says how to split it ([#230](https://github.com/wildintelproject/wildintel-publisher/issues/230))
- Docs: Camtrap DP like the other products: its page rewritten (what it is, raw layout, the metadata and the preprocessing, validation, what is published, where it can be published), and its web guide rewritten for the real wizard, with a screenshot of each step taken from the real app by `npm run screenshots:camtrapdp` ([#220](https://github.com/wildintelproject/wildintel-publisher/issues/220))
- Docs: the Software Application like the AI Dataset, the AI Model and the Image Gallery: its page rewritten (what it is, the raw layout, `CITATION.cff`, `codemeta.json` and `software.yaml` with a section per key, validation, the files of the export one by one), a web guide with a screenshot of each step taken from the real app by `npm run screenshots:software` (it serves the example repository over HTTP with a small local git server), a page for Zenodo and B2SHARE each, and a section in the command-line guide ([#218](https://github.com/wildintelproject/wildintel-publisher/issues/218))
- The editor of an AI Model asks for the given names and the family names of each author apart, as the one of the AI Dataset does: the name is written from them, a single name from `model.yaml` is kept until both are filled in, and an author with only one of the two is refused. The web guide of the model has the screenshots of the zip and the address routes and of the errors, 20 in all ([#214](https://github.com/wildintelproject/wildintel-publisher/issues/214))
- Docs: the AI Model has its page in each repository of the Publishing section (Hugging Face Hub, Zenodo and B2SHARE: what is stored there and what reaches the record), its entry in their menus and tables, a section in the CLI guide, and a link from the web guides of Zenodo and B2SHARE. The page of the product says that the `description` of a record is the key of `model.yaml`, not the README ([#212](https://github.com/wildintelproject/wildintel-publisher/issues/212))
- Docs: the Image Gallery like the AI Dataset and the AI Model: its page rewritten (what it is, the raw layout, `gallery.yaml` with a section per key, `catalog.csv`, validation, the files of the export one by one), a web guide with a screenshot of each of the 16 steps taken from the real app by `npm run screenshots:gallery`, a page for Hugging Face Hub, Zenodo and B2SHARE each, and a section in the command-line guide ([#216](https://github.com/wildintelproject/wildintel-publisher/issues/216))
- Docs: the web guide of the AI Model, with a screenshot of each of the 15 steps of the wizard taken from the real app by `npm run screenshots:model` (it starts the backend with a throwaway home folder, made-up tokens, nothing is sent) ([#210](https://github.com/wildintelproject/wildintel-publisher/issues/210))
- Docs: the page of the AI Model is written like the one of the AI Dataset: what it is and how it can be given, its layout and weights, `model.yaml` with a section per key and a complete example, validation, the files of the export one by one, and where it can be published. The authors of a `model.yaml` can also be given as `given_names` and `family_names`. The README of Zenodo and B2SHARE no longer starts with the header that only Hugging Face Hub reads, and the `CITATION.cff` of a model or of software says "model" or "software" and not "dataset" ([#208](https://github.com/wildintelproject/wildintel-publisher/issues/208))
- AI Dataset: a new content check, *No image carries GPS coordinates*, fails (it starts as *Must pass*) when an image has a latitude or a longitude in its EXIF data; `data.yaml` accepts `split_method`, `intended_use`, `personal_data` and `known_biases` (written to `methodology.md` and `dataset_metadata.json`, edited in the *Documentation* section); an author can have `given_names` and `family_names`, which the editor asks for and which Zenodo, B2SHARE and `CITATION.cff` tell apart (`CITATION.cff` also keeps the ORCID of such an author); and the page of the AI Dataset says what happens to a segmentation polygon and that the period of collection is edited as *Acquired from* and *Acquired until* ([#205](https://github.com/wildintelproject/wildintel-publisher/issues/205))
- AI Dataset: three new checks in the wizard that read the images: the same image in more than one split (leakage), the same image twice inside a split, and look-alikes between splits (a difference hash; off by default because it decodes every image) (#203).
- Web: the GBIF form can host the zip GBIF reads in an S3 bucket of archives of your own (check first, then host), and registers the address it gives instead of the one Hugging Face Hub suggested.
- Camtrap DP: `product generate-metadata --work-dir` does the preprocessing (anonymized coordinates, randomized media ids) on a copy of the package, with the images linked, and leaves `--input-dir` byte for byte as it was. Without it, those two options are refused unless `--in-place` is given.
- Camtrap DP: the published `datapackage.json` says what was done to the data in a `wildintelPublisher.preprocessing` block.
- Camtrap DP: `s3 publish-archive` (and `POST /api/s3/publish-archive`) hosts the `camtrapdp-remote.zip` that GBIF reads in an S3 bucket other than the one of the images, at `<prefix>/<name>/<version>/camtrapdp-remote.zip`: it is built apart, checked (nothing is uploaded if GBIF would refuse or empty it) and never overwritten.
- S3 remotes have a kind, `images` or `archives`: the wizard offers only the first for the images, and the archive is refused in an `images` bucket.
- Camtrap DP: `product publication-checks` (and `GET /api/product/publication-checks`) checks a package before it is published: identifiers given to more than one row, references to what does not exist, a license for the images, addresses that are not public or are signed, machine observations that do not say how sure they were and, if asked, whether a sample of the public addresses answers with an image.
- S3: uploading the images writes `media_manifest.json` (where each image came from, without its token, its public address, its SHA-1 and SHA-256 and what was done) and it is published beside the package.
- Web: the image gallery editor has a **Catalog** tab to edit `catalog.csv` as a table, with import and export of the CSV, what each image still lacks and the rows that match no image. New `GET /api/image-gallery/catalog` and `POST /api/image-gallery/update-catalog` (#184).
- Image gallery: `thumbnails: {size: 256}` in `gallery.yaml` adds a small JPEG of each image under `thumbnails/` in the publication, without EXIF data. The editor has the field (#183).
- AI model: `code_license` says the license of the code apart from that of the weights, and the model card names each (weights, code, base model). The record is related to its base model as `isDerivedFrom` when `base_model.url` is a DOI or a web address. The editor takes the code license (#182).
- Image gallery: the images, `catalog.csv` and `gallery.yaml` are checked against each other (rows without image, images without row, repeated `image_id`, dates outside the period, exact GPS left in the EXIF when the coordinates are hidden, licenses that the record cannot carry). The result is the **Checks** section of `quality_report.md` and warnings when preparing (#181).
- Web: the step to choose repositories shows how complete the description of a software, an AI model or an image gallery is at each level (required, recommended, advanced) and what it lacks, from the new `GET /api/product/completeness`. It is advice: it never blocks (#179).
- Web: the image gallery editor has four tabs and shows the sections of `gallery.yaml` that it used to only keep: language, keywords, credit, contact, contributors, grants, publications, related works, how the images were obtained, selection, processing, privacy (coordinates and GPS) and ethics (#177).
- Web: the software editor takes the new keys of `software.yaml`: runtime platform, category, hardware, build instructions, continuous integration, installation, a minimal example, how to contribute and release notes (#175).
- Image Gallery: `privacy.coordinates` is applied: `generalized` rounds the coordinates of the published catalog to `privacy.coordinate_decimals` places and `omitted` removes their columns, in the zip, in `image_catalog.csv` and in the report; a warning if the images still carry a GPS position (#169).
- Software, AI model and image gallery: `product completeness` and the end of `product generate-metadata` say how complete the description is at three levels (required, recommended, advanced); only the required level matters to publish (#169).
- Software: the record archives the code also from the command line; it is cited as software (`type: software` in CITATION.cff, `[Computer software]` in the citation; the same for an AI model); the link to documentation on a branch is fixed to the tag of the version; new optional keys in `software.yaml` (runtime platform, category, release notes, build instructions, continuous integration, installation, usage, contributing, hardware, copyright holders), `readme` in `codemeta.json`, and a description of the record with the requirements, the installation and what it holds (#167).
- Web: after reading a software repository, an editor in three sections (Overview & Core, Credits & Rights, Funding & Related works) shows and saves to the metadata of the publication its title, description, license, repository, documentation, language, keywords, technical details, authors with ROR, contact, contributors with a DataCite role, grants, publications and related works (#163).
- Software: the repository may have a `software.yaml` (language, grants, contact, contributors with a DataCite role, related works, programming languages, operating systems, requirements, documentation) beside its `CITATION.cff`; its `keywords`, `contact` and `references` and a `codemeta.json` it already has are read too. The Zenodo record is of type Software, with the contributors, the related identifiers (repository at its tag, documentation, related works) and a generated `codemeta.json` (#161).
- Image Gallery: an optional `catalog.csv` with data about each image (title, caption, alternative text, species, tags, date, place, credit), optional sections in `gallery.yaml` (language, grants, acquisition, selection, processing, privacy, ethics) and, in the record, `image_catalog.csv`, `gallery_metadata.json`, `data_dictionary.md`, `quality_report.md` and, if there is something to say, `methodology.md`. The format, media type, size, resolution, GPS flag and hash of each image are read from the files. Rights and provenance per image (creator, source, copyright holder, license), keywords, contact, contributors and related works for the record, `privacy.strip_gps` to remove the GPS position from the published copies, a contact sheet that Zenodo previews, and a description of the record that does not run its headings into the text (#165).
- Web: the cards of the first step of the wizard are smaller, four to a row, in the order AI Dataset, AI Model, Software, Camtrap DP and Image Gallery (#159).
- Web: the editor of an AI model shows the sections of `model.yaml` in the same four groups as the one of a dataset (Overview & Core, Credits & Rights, Funding & Notes, Documentation): base model, weights, training, evaluation, inference, usage and compatibility, language, grants, related publications, contact and the ROR of an author. Saving it keeps every section of `model.yaml` (#157).
- AI model: `model_metadata.json` lists the weights with their format, size and SHA-256; new optional sections `artifact`, `inference` (and its document `inference.md`) and more data in `training` (seed, code commit, library versions, split, augmentation, checkpoint criterion, optimizer, scheduler, duration), `evaluation` (images, objects, thresholds, comparison with the base model) and `usage` (operating systems, PyTorch, CUDA, GPU, RAM, VRAM, CPU, compatible frameworks) (#155).
- AI model: the Zenodo record is of type "Model"; optional sections of `model.yaml` (intended use, base model, training, evaluation, usage, language, grants, related publications, contact) from which `model_card.md`, `evaluation_report.md`, `reproducibility.md` and `model_metadata.json` are written, beside the README (in `documentation/` on Hugging Face Hub); a warning when the license differs from the one of the base model; Zenodo gets the language, grants, references and contact person (#153).
- Zenodo: the README of a record in the sandbox shows its DOI too, with a note that it is only for testing, and `zenodo sync-doi` writes it in the README of the Hugging Face export (a real record is cited by its address, as before).
- Web: the metadata step of an AI Dataset ("Describe your dataset") is shown in four sections (Overview & Core, Credits & Rights, Funding & Notes, Documentation), each with its state, and Back and Continue move between them; the steps of the publishing wizard are cards. Choosing a section puts the cursor in its first field, centred on the screen, with a short transition (#151).
- AI Dataset: `language`, `grants` and the `related_publications`, `contact` and `ror` of an author of `data.yaml` reach the Zenodo record (language, grants, references with their DOI as related identifiers, a *Contact person* contributor) and `dataset_metadata.json`, and can be edited in the web app. `ror` also in the authors of the settings (#149).
- YOLO: the documents of the dataset (methodology, annotation guidelines, data dictionary, quality report) are also written
  to Hugging Face Hub, in a `documentation/` folder, and the README lists them. The annotators are listed like the
  authors (name, organization, ORCID) in `data.yaml` and in the editor; a bare name still reads.
- AI Datasets: optional documentation sections in `data.yaml` (`acquisition`, `annotation`, `inclusion_criteria`, `preprocessing`, `limitations`, `usage`, `related_publications`, `contact`), edited in the web app, from which Zenodo and B2SHARE records get `methodology.md`, `annotation_guidelines.md`, a data dictionary, a quality report and `dataset_metadata.json` beside the README (#144).
- Zenodo: the description of the record of an AI Dataset ends with its classes, what `yolo.zip` holds, the documents beside the README and how to cite, for when the README does not render; the period of `acquisition` is also the period of the data in the record, if `collection_period` is not given.
- AI Dataset: **Settings → Products → AI Dataset** sets a default license (the one the editor proposes when `data.yaml` has none) and a text added at the end of the README's *Acknowledgements*, `[PRODUCT.yolo]` in `settings.toml` (#147).
- An NDJSON file can also be given as its folder when the folder has no data.yaml and holds just that one file; with several, the app says to give one. The ZIP… button is now ZIP / NDJSON… and lists and accepts `.ndjson` files (#140).
- Each release of the web app also has a Windows installer with a wizard, `wildintel-publisher-installer-X.Y.Z-windows-x64.exe`, made with Inno Setup. It installs for the user with no administrator rights, adds a Start menu entry (and a desktop shortcut if asked), and is uninstalled from "Installed apps". The portable `.exe` is still published (#46).
- Each release of the web app also has a `.deb` and a `.rpm` package for Linux, built on Ubuntu 22.04 so that they run on many distributions. They install the app in `/opt/wildintel-publisher`, the command `wildintel-publisher` and an entry in the applications menu (#47).
- An AI Dataset can be given as an Ultralytics NDJSON file or the address of one: its images are downloaded and the dataset is built as `images/<split>` and `labels/<split>` with a `data.yaml`. Only object detection is read; an expired address is told by the name of the image (#130).
- The authors of a dataset, a model, a gallery and the settings take an ORCID iD (checked with its check digit), and an AI dataset or an AI model takes keywords (#134). The ORCID goes to CITATION.cff, Zenodo and B2SHARE; the keywords go to CITATION.cff, Zenodo, B2SHARE and the tags of the Hugging Face card.
- **Sources and Products on or off** in Settings, as in wildintel-uploader: Trapper and Agouti each have a "Use" switch (and a dot on their tab), and so does each product, whose own settings can be edited while it is on. The wizard offers only what is on; everything is on at first, and one product must stay on (#132, #133).
- **Roboflow layout** for an AI Dataset: a dataset written as `<split>/images` and `<split>/labels` (`valid` for validation) is taken in the web app, which arranges it as `images/<split>` in its working copy (files linked, your folder untouched) (#128).
- **Normal and expert mode** (`GENERAL.mode`), as in the other WildINTEL apps: normal shows what most people need; expert also shows the log, the tuning of downloads and transfers, Reports, Config and Backups in Settings (#120).
- A Camtrap DP can be fetched from an Agouti project, with an API key of Agouti.
- The `LICENSE` file (GPL v3.0 or later), which the README already linked to, and the license in the package's
  data and the *About* page of the manual, as in wildintel-uploader.
- Web: the header shows the ring of the WildINTEL project beside the app's icon, and the footer links to
  the project on GitHub, Bluesky, Facebook and its website, with the copyright linking to the website.
  The welcome screen and the *About* card of the settings say "A tool of the WildINTEL project" — all
  as in wildintel-uploader.
- CLI/Web: Zenodo records now get the **copyright** (the same "© <year> <rights holders>" text as the
  `CITATION.cff`, from `copyright_holders`) and, when known, a **"Collected" date** with the data
  collection period under *Dates*. The period comes from Camtrap DP's `temporal` or, for a YOLO
  dataset, from an optional `collection_period` (`start`/`end`, `YYYY-MM-DD`) in `data.yaml`; an
  invalid one is ignored.
- New example, `examples/yolo-dataset-extras`: a small synthetic AI Dataset with bounding boxes, empty
  images, authors with affiliations, a publisher, extra funding text and an `additional_info/` folder.
- Web: the *General* section of the settings page has an **Update** button: *Check updates* looks
  for a newer web-app release (`web-vX.Y.Z` tags only, never a CLI release) and, if there is one,
  becomes *Tap to download X.Y.Z* (the build for your OS). If the check can't be done (offline...)
  it says so and becomes *Tap to retry*.
- CLI/Web: **several configs**. The settings page has a new *Config* section listing the settings
  files, with the active one marked; the **+** button creates a new file with the default values
  (stored in `configs/` next to `settings.toml`), and each card can be activated, opened in the
  file manager (its folder) or downloaded. Everything — wizard, CLI and settings page — reads and
  saves the active config; the original `settings.toml` stays the "Default config".
- Web: new **Authors** section in the settings page (`[[PRODUCT.authors]]` in `settings.toml`),
  like Organizations: a list of saved authors (name and affiliation) that the AI Dataset (YOLO)
  metadata step can add with one click ("Add a saved author…"). It starts with the authors of the
  Doñana National Park Dataset.
- Web: the AI Dataset (YOLO) metadata editor has an **Additional funding text** field (Markdown,
  saved as `funding` in `data.yaml`) that is appended to the README's *Funding* section, after the
  standard WildINTEL text.
- CLI/Web: an AI Dataset (YOLO) now publishes **every extra file or folder** that came with
  it (statistics, lists, papers...), not just `data.yaml`, `images/` and `labels/`: they are
  gathered under an `additional_info/` folder, so they can never collide with the generated
  `README.md`, `LICENSE` or `CITATION.cff`. A dataset's own `additional_info/` folder is
  kept as it is, unless there are also loose extras: then its contents move to
  `additional_info/additional_info/`. The dataset check warns about what gets moved, about an existing
  `images/<split>/metadata.jsonl` (kept as `SOURCE_metadata.jsonl`) and about `data.yaml`
  changes made in the wizard.
- CLI/Web: Zenodo, B2SHARE and GBIF now keep **separate settings per environment**
  (sandbox and production): access token (GBIF: username/password), Zenodo communities,
  B2SHARE community UUID, and GBIF publishing organization/installation UUIDs. The
  settings page shows a Sandbox and a Production column for each, the wizard picks the
  saved values of whichever environment is selected, and `config set` takes
  `sandbox_<field>` / `production_<field>`. A `settings.toml` written by an older version
  is migrated automatically (its single value goes to the environment that was
  selected). The `ZENODO_TOKEN`/`B2SHARE_TOKEN`/`GBIF_USERNAME`/`GBIF_PASSWORD` environment
  variables still take priority for both.
- Web: publish Camtrap DP to GBIF from the wizard, alongside Hugging Face Hub, Zenodo, and
  B2SHARE — previously CLI-only.
- CLI/Web: add a new "software application" product type, now also selectable in the web
  wizard — its source is a git repository, fetched via `git clone`, and it publishes to
  Zenodo/B2SHARE only. The repository must have a
  [`CITATION.cff`](https://citation-file-format.github.io/) at its root — it's the sole
  source of the product's own title/description/version/license/authors (same standard
  this project's own generated exports use for every product type). Zenodo is mandatory
  for it in the wizard — pre-selected and not deselectable, since its DOI is always the
  one used to cite the software.
- CLI/Web: `gbif register`/the wizard's GBIF form send the product's `homepage` (when
  known) to the GBIF Registry.
- Web: a **Validate archive** button on the GBIF form downloads the archive URL upfront,
  checks it's a real zip, and validates it against the official Camtrap DP schema —
  catches the exact failure GBIF's own `CAMTRAP_DP` crawler otherwise hits silently (a
  crawl that finishes with no records and no error visible anywhere in this project).
- CLI/Web: Camtrap DP can now also be obtained from a **Public URL** — a third source
  alongside Trapper and a local directory — pointing at an already-published zip archive,
  downloaded and validated against the official schema on the way in. That same URL is
  then directly reusable as GBIF's own archive URL, already confirmed public and valid,
  without the local-copy-vs-archive-URL distinction the other two sources have.
- CLI/Web: `gbif register` now also fetches and stores the dataset's DOI — some
  organizations have their own DataCite arrangement configured with GBIF, which makes it
  auto-mint one on registration (entirely GBIF/organization-side, not something this tool
  requests). New `gbif sync-doi` command/web endpoint reflects it into an already-prepared
  Hugging Face Hub export's `CITATION.cff`, same as `zenodo sync-doi`/`b2share sync-pid`.
  When the web wizard publishes Hugging Face Hub and GBIF together in the same run, this
  sync now happens automatically — unlike Zenodo/B2SHARE's DOI/PID (already known before
  Hugging Face Hub gets tagged, so it's cross-referenced for free), GBIF's own DOI is only
  known after its registration call, which always runs after Hugging Face Hub's own publish
  — the "All done!" screen's "Sync DOI" section now only shows up as a manual fallback, for
  whenever GBIF was registered standalone (without Hugging Face Hub in the same run) or the
  automatic attempt itself failed.
- CLI/Web: an opt-in **anonymize coordinates** option for Camtrap DP rounds
  `deployments.csv`'s `latitude`/`longitude` to a fixed number of decimal places
  (2 by default, ≈ 1.1 km) — a privacy option for sensitive camera-trap
  locations (poaching risk, protected species, private land). Deterministic
  (not a random offset), so the same deployment gets identical rounded
  coordinates on every repository it's published to. Applied once, as a
  product-level preprocessing step when `metadata.json` is first generated
  (`product generate-metadata --anonymize-coordinates --coordinate-decimals`
  on the CLI; the option appears once a Camtrap DP source is picked, Step 1,
  in the web wizard) — every repository that later prepares its own export
  from that same input inherits the already-anonymized coordinates
  automatically, with nothing extra to configure per repository.
- CLI/Web: a DOI/PID cross-referenced into a Hugging Face Hub export — whether from the
  same run's `doi_populate` step, or a later `zenodo sync-doi`/`b2share sync-pid`/
  `gbif sync-doi` — now also updates its `README.md`'s own "## Citation" section (which
  cites the export's own repo URL by default), not just `CITATION.cff` as before.
- CLI/Web: a software application's raw source now switches to the git tag matching
  `CITATION.cff`'s own `version` (trying `1.2.0`, then `v1.2.0`), once, right after
  `metadata.json` is generated — previously only the default branch's current commit was
  ever used, so an export could end up citing one version while actually shipping a
  different (possibly unreleased) one. Falls back to today's behavior (the default
  branch's latest commit) when neither tag exists, e.g. a repository that doesn't tag
  releases.
- CLI/Web: an opt-in **randomize media IDs** option for Camtrap DP replaces every
  `mediaID` in `media.csv` that isn't already a UUID with a freshly generated one,
  keeping `observations.csv`'s own `mediaID` references in sync — keeps published
  mediaIDs from leaking the original export's own numbering convention, and collision-free
  if this data is later merged with another project's/repository's. Same "applied once,
  as a product-level preprocessing step when `metadata.json` is first generated" shape as
  **anonymize coordinates** (`product generate-metadata --randomize-media-ids` on the CLI;
  a checkbox next to "Anonymize deployment coordinates" in the web wizard, Step 1).
- CLI/Web: `trapper download`/the wizard's Trapper source form can now include
  event-level (aggregated) observations in the fetched Camtrap DP package, alongside the
  media-level ones already included — Trapper's own API defaults this off
  (`include_events=false`); wildintel-publisher now always sends it explicitly, defaulting
  it **on** instead (`--include-events/--no-include-events` on the CLI; an "Include
  events" checkbox, checked by default, once a deployment is selected in the web wizard).
- Web: a Software Application git clone with no `CITATION.cff` at its root (or any other
  `ProductAdapter.validate` failure) now shows the actual error message on the package
  confirmation screen — it used to fail silently, leaving **Next** permanently disabled
  with no indication why.
- CLI/Web: whether the git tag matching `CITATION.cff`'s own `version` was actually found
  (see the "Which commit gets published" entry above) is no longer CLI-only — the web
  wizard now shows the same outcome as a note on the package confirmation screen: a green
  confirmation naming the tag if one matched, or an amber warning if it didn't (publishing
  from the default branch's latest commit instead).
- CLI/Web: a Software Application published in **Mirror** mode's self-contained zip
  (`zenodo prepare --self-contained`/`b2share prepare --self-contained`) now bundles the
  clone's own files under their real names (e.g. the repository's own `README.md`),
  instead of a `SOURCE_`-renamed copy sitting alongside a newly-generated file of the same
  original name — `SoftwareAdapter.bundle_local_zip` now reads directly from the untouched
  clone, since a whole-repo mirror has nothing product-specific for `prepare()` to
  transform first (unlike Camtrap DP's private-media filtering/image download, which must
  still run before anything gets zipped there).
- CLI: `zenodo prepare --self-contained`/`b2share prepare --self-contained` now produce a
  Camtrap DP archive directly usable as GBIF's own `--archive-url`, without needing
  Hugging Face Hub published in the same run — the self-contained `camtrapdp.zip` nests
  its files inside a single root folder and gets `gbifIngestion.observationLevel`
  injected into its own copy of `datapackage.json` (the same two fixes
  `camtrapdp-remote.zip` already has for Hugging Face Hub). Their own **Link** mode
  (`--hfh-repo-id`) now also generates a `camtrapdp-remote.zip` alongside the loose
  tables — no images embedded, since `media.csv` already points at real Hugging Face Hub
  URLs by that point.
- CLI/Web: GBIF's own **Validate archive** check (`gbif.validate_camtrap_dp_archive`) now
  also rejects a Camtrap DP archive whose `media.csv` has any `filePath` that isn't an
  absolute `http(s)://` URL — a relative or local filesystem path (valid Camtrap DP on its
  own, e.g. a self-contained package) never resolves to anything once GBIF's crawler has
  decompressed and discarded the archive, silently leaving every occurrence record with no
  working media link.
- CLI: `zenodo prepare --self-contained`/`b2share prepare --self-contained` (Camtrap DP
  only) now resize the already-downloaded images uniformly before bundling them into
  `camtrapdp.zip`, whenever their combined size would otherwise exceed the repository's
  own per-file upload cap (50 GiB on Zenodo, 20 GiB on B2SHARE) — a single, upfront scale
  factor keeps the whole dataset at one consistent resolution, never shrinking an image's
  longest edge below `--min-image-edge` (640px by default). `camtrapdp.zip`'s final size
  is still checked against the limit afterwards regardless (`--max-zip-file` to override
  it, `--no-fit-archive-size` to disable resizing) — `prepare` now fails with a clear
  error instead of letting the much later upload silently fail once it hits the platform's
  own cap.

- Web: an AI Dataset (YOLO) now gets the same metadata step as Camtrap DP. Its local
  directory is never modified: the wizard works on a session copy of `data.yaml` (images
  and labels keep being read from the original), shows the dataset's classes, images per
  split and validation warnings, and edits the descriptive keys this tool adds to
  `data.yaml` — title, description, version, homepage, license (picked from a list of
  common ones, CC-BY-NC-4.0 by default), authors, publisher and rights holder.
- CLI/Web: YOLO datasets are now validated with Pydantic before publishing: `data.yaml`
  (split paths under `images/`, `nc` matching `names`, a `names` mapping with consecutive
  ids) and every line of every `labels/` file (class id within `nc`, normalized
  coordinates in [0, 1], a box or a polygon), reporting the file and line of the first
  problems. Images without labels, labels without images, non-image files and a declared
  but empty `test` split are warnings, not errors.
- CLI/Web: a YOLO `data.yaml` can carry `publisher` and `copyright_holders`, credited in
  `CITATION.cff`'s `preferred-citation` and the README's citation line, like a Camtrap
  DP's publisher/rightsHolder contributors.
- CLI/Web: the YOLO README has a new "Dataset statistics" section (images, labeled images
  and objects per split, objects per class), and its "Contributing" section points at the
  dataset's own `homepage` — left out when there is none.
- CLI/Web: a YOLO split with more than 10,000 files in one folder is spread, on Hugging
  Face Hub only, over hash-named subfolders (`images/train/3f/…`, labels alongside) to
  stay under Hugging Face Hub's per-folder limit — still valid YOLO. Everything
  downstream (the next repository in the chain, local output folders) gets the original
  layout back.
- CLI/Web: Zenodo records now show `README.md` as their default file preview instead of
  `checksums-sha256.txt`, the first previewable file alphabetically.

- Web: the metadata step now asks first whether this is a **new dataset** or a **new
  version** of one already published. For a new version, one identifier from any
  repository (a Hugging Face Hub dataset, a Zenodo/B2SHARE record or a GBIF dataset — id,
  URL or DOI) is enough: the others are found through the links between them, always at
  their latest version. The next version number is suggested (and one that isn't newer
  is refused), and every repository's form comes pre-filled — same Hugging Face Hub
  repository, Zenodo/B2SHARE record to create the new version from, GBIF dataset to
  update. For a new dataset those fields are hidden, and the Hugging Face Hub form warns
  when the repository already exists. Zenodo/B2SHARE records now also link back to the
  Hugging Face Hub dataset published in the same run, so it can be found from them later.

- CLI/Web: Camtrap DP and YOLO exports to Hugging Face Hub now carry `task_categories`,
  `tags` and `size_categories` in their README's frontmatter, so the dataset shows up
  under the Hub's own discovery filters instead of only full-text search.
  `size_categories` is computed from what's actually on disk (media/image count), never
  hand-maintained. A YOLO export also gets an `images/<split>/metadata.jsonl` alongside
  the usual `images/`/`labels/` layout, in the format Hugging Face's `ImageFolder` loader
  recognizes for object detection — the Hub's Dataset Viewer can then render each image
  with its bounding boxes.

### Fixed
- The YOLO step of the wizard refused a Roboflow folder or zip, and a folder holding one NDJSON file, with the errors of the layout the app arranges itself: it checked the folder as it was before making the working copy. It now makes the working copy first and checks that; a folder with no working copy is still read as it is, to say what is wrong (#142).
- A test of the publishing use cases that failed now and then on a busy machine (a run was started again after it had already finished) no longer does.
- The configuration assistant of the command line does not ask for `TRAPPER.enabled` and `AGOUTI.enabled`, which only the web app uses (#132).
- The `classes` of an AI model's model.yaml written as a mapping are put in the order of their numbers ("10" no longer comes before "2"), and a mapping that cannot be numbered 0, 1, 2… (a key that is not a number, a gap) is refused with a message instead of a server error or a silent renumbering (#124, #125).
- A zip address with a password given for an AI model or an image gallery is no longer kept in the session, nor answered back (#123).
- A dry run no longer deletes the session of the wizard with its working copy, so the real publication can follow it (#122).
- YOLO: two images that differ only in their extension are both listed with their boxes in `metadata.jsonl`; a file in
  a folder named like one of the app's records has its checksum.
- YOLO: the label files of a split with no images are checked like the rest, and warned about.
- YOLO: the checks now say which files of `images/` and `labels/`, outside `train`, `val` and `test`, will not be
  published.
- YOLO: preparing an export again in the same folder no longer overwrites the `metadata.jsonl` the dataset came with.
- Publishing to several repositories: the `CITATION.cff` and `README.md` patched with the DOIs of the others now
  reach Zenodo and B2SHARE, which kept the first ones. Records already published may lack those identifiers.
- Web: a publication that failed after Hugging Face Hub tagged its version can be resumed, and *Retry* resumes the
  session instead of starting a new publication.
- Web: resuming a dry run no longer asks for credentials, nor does resuming with its prepared files gone fail with an
  unforeseen error.
- GBIF: the new endpoint is added before the old one is deleted, so a failure never leaves the dataset without one.
- An image half written by an interrupted run is no longer published as it is.
- Zenodo and B2SHARE: a record of the sandbox in a folder is no longer reused for production, or the reverse.
- S3: a dry run no longer rewrites `filePath` of `media.csv` with addresses where nothing was uploaded.
- Web: when the earlier changes of a publication cannot be applied, the wizard says that they are not in what it shows.
- `config set` takes the GBIF installations, written as JSON.
- Software: when the tag of the version cannot be checked out (for example, a file changed in the clone is in the
  way), the app says so, with what git answered, instead of failing with an unforeseen error.
- Software: when a repository has its own `metadata.json`, the copy kept as `SOURCE_metadata.json` is now that of
  the version published, not that of the default branch.
- Web: a second instance of the app can no longer start, resume or discard a session whose download or publication is
  going in the first one.
- Web: a download, publication or S3 upload that cannot be started is no longer left as running.
- Web: a publication that is going can no longer be started or resumed again, which ran two on the same files
  (the API answers 409).
- Web: a session whose download or publication is going can no longer be discarded, which deleted its folder while it
  was in use.
- Web: a download that is going can no longer be resumed, which started a second one into the same folder.
- Web: a publication whose session cannot be prepared (a full disk) now ends with its error, instead of showing as
  running for ever.
- CLI/Web: the highest version of a published dataset no longer depends on the order of its tags; a pre-release goes
  before its release (`1.0-beta` < `1.0`) and a tag that is not a version before every version.
- Web: an upload of images to S3 that the server fails is tried again, as it was meant to; refused keys are not.
- The web API rejects an environment that is not `sandbox` or `production`. One saved by mistake left
  `settings.toml` unreadable.
- S3 remotes copied by hand in `settings.toml` with the same `id` no longer share their keys.
- Web app: the browser opens once the server answers, not after a fixed wait.
- Finding a previous version works for a Hugging Face dataset without `CITATION.cff`, and with no environment
  configured for Zenodo or B2SHARE.
- A publish can no longer leave `metadata.json` or a record half written, and a damaged session says it cannot be
  resumed.
- A zip with entries named to climb out of its folder is rejected instead of writing there.
- Reports saved at the same moment no longer overwrite each other, and keep their order across a change of time.
- Zenodo, B2SHARE and GBIF settings with no environment use the sandbox one instead of failing.
- Web on Windows: the app no longer picks a port another program is using.
- Web (Camtrap DP): the question about uploading the images to S3 must be answered before leaving its step. It could
  be skipped, which left Continue disabled on the next step with nothing saying why.
- Web: downloading the log from the settings no longer fails because the app writes in it while it is being sent.
- Before extracting a downloaded zip, the app checks that its contents fit on the disk, instead of filling it up.
- A publish stops if `metadata.json` is there but cannot be read, instead of going on without checking that the
  repository takes that type of product.
- Secrets (tokens and passwords) are no longer part of what the settings print of themselves, so they cannot end up in a log or a traceback.
- Getting a software project from a git repository no longer stops to ask for a user name or password in the
  terminal: it fails with git's message. Saved credentials still work.
- CLI: `b2share release` uses the token of the environment the record was uploaded to, not the one the
  settings say now: a production record released while `sandbox` was configured used the sandbox token.
- Web: a session id that is not one (such as `..`) is now refused, so discarding a session can't remove a
  folder outside the sessions folder.
- CLI: `zenodo release` used the token of the environment currently set in the settings instead of the
  one the record was uploaded to, so releasing a production record while `ZENODO.environment` was still
  `sandbox` failed with a 403. It now reads the environment from `zenodo_record.json`.
- CLI/Web: `camtrapdp-remote.zip` (built for GBIF's own `--archive-url`) packed its four
  files loose at the zip's own root — GBIF's `CAMTRAP_DP` crawler unpacks the archive and
  requires exactly one root directory in the result (`org.gbif.utils.file.CompressionUtil`
  errors with "More than one root directory" otherwise), so the crawl finished `NORMAL`
  but indexed zero records — no images, no occurrences, no error visible anywhere in this
  project (a *different*, later failure mode than the earlier `finishReason: ABORT` one).
  The four files now nest inside a single top-level folder inside the zip.
  `gbif.validate_camtrap_dp_archive`/the **Public URL** source
  (`camtrapdp_source.fetch_camtrap_dp_archive`) now locate `datapackage.json` correctly
  either way (see `common.find_camtrap_dp_root`).
- CLI/Web: even past that fix, GBIF's own Camtrap DP -> Darwin Core conversion (the
  `camtrapdp`/`camtraptor` R packages it runs internally) only keeps observations whose
  `observationLevel` matches a `gbifIngestion.observationLevel` field in `datapackage.json`
  — defaulting to `"event"` when that field is absent. Trapper's own exports (and every
  example bundled with this project) are always media-level (`observationLevel: "media"`
  on every row), so every dataset published so far got silently filtered down to zero
  occurrences at GBIF, with no error surfaced anywhere in this project, the GBIF Registry
  API, or the dataset's own page. `camtrapdp-remote.zip` now sets that field automatically,
  detected from `observations.csv` itself (see `common.write_remote_zip`).
- CLI/Web: Camtrap DP mirror mode (`hfh prepare`'s default, and the wizard's own
  **Mirror** option) only ever tried to download `media.csv`'s `filePath` as an absolute
  `http(s)://` URL — the right behavior for Trapper-sourced (or **Public URL**-fetched)
  media, but for an already-local, self-contained package whose `filePath` is instead a
  path *relative to the package itself* (the standard's own alternative form, and what
  `examples/camtrapdp/` uses), every row silently failed to download with no image ever
  reaching `images/`, and mirror mode ended up behaving exactly like link mode — no error
  surfaced anywhere in the wizard. Mirror mode now copies these straight from the local
  package instead of attempting a network fetch.
- CLI/Web: the archive URL suggested for GBIF registration (and the CLI guide's own
  example) pointed at a bare `datapackage.json` — GBIF's `CAMTRAP_DP` crawler downloads
  that URL and decompresses it itself, so a bare descriptor silently fails to crawl
  (`finishReason: ABORT`, nothing ever indexed, no error visible anywhere in this
  project). `hfh upload` (mirror mode) now also generates `camtrapdp-remote.zip` — built
  right after `media.csv` gets rewritten to real Hugging Face Hub URLs, so it's both a
  real, decompressible zip archive *and* has media references GBIF can resolve once
  extracted on its own. (The existing `camtrapdp-local.zip` isn't a fit either — its
  `media.csv` uses paths relative to a sibling `images/` folder, meaningless once
  extracted in isolation.) Every archive-URL suggestion/example now points at
  `camtrapdp-remote.zip`.
- Web: `POST /api/software/clone` was a plain (non-`async`) route calling code that
  scheduled a background `asyncio` task — with no event loop running in the worker
  thread FastAPI runs sync routes in, the clone silently never started and the status
  poll would hang forever. Now `async def`, matching every other background-task route.
- CLI/Web: preparing a software application for Zenodo/B2SHARE (`zenodo prepare`/
  `b2share prepare`, or the wizard's own Zenodo/B2SHARE steps) crashed outright —
  `write_readme` looked for a `README-software-body.md.j2` template that never existed,
  so every attempt failed with an uncaught `TemplateNotFound`. New template (shared by
  Zenodo/B2SHARE) fixes this.
- CLI/Web: even past that fix, software's own **Link** mode (the non-mirror choice on
  Zenodo/B2SHARE's "Mode" section) was broken in two ways: it cited a Hugging Face Hub
  placeholder URL (`REPLACE_WITH_HF_USER/dataset`) that never resolves to anything, since
  software has no Hugging Face Hub target at all; and, since `SoftwareAdapter.prepare`
  ignored the mode entirely and always copied the whole repository loose, any file inside
  a subdirectory (`src/`, `lib/`, ...) silently never reached Zenodo/B2SHARE — both
  services only ever upload files sitting directly at the export's own root, not
  recursively. Relabeled **Reference only**: copies no source code at all, and cites the
  repository directly (`CITATION.cff`'s `repository-code`/`url`, or the git remote) —
  only `README.md`/`CITATION.cff`/`LICENSE`/checksums get published, giving the software
  a citable DOI/PID without duplicating code that already has a canonical home.
- CLI/Web: `metadata.json` — internal pipeline bookkeeping (`product_type`,
  `publish_history`) — was being uploaded verbatim to Hugging Face Hub/Zenodo/B2SHARE
  alongside the actual export, and listed in `checksums-sha256.txt` as if it were part of
  the published record. It still stays in `output_dir` (every repo that later chains off
  of it, or re-reads it during upload/release, still needs it there) but is no longer
  sent to any repository or included in the checksums manifest.
- Web: when Hugging Face Hub and GBIF are both selected, the GBIF form's Archive URL
  used to always lock to Hugging Face Hub's own `camtrapdp-remote.zip` — but that file is
  only ever generated in Hugging Face Hub's **Mirror** mode (see `hfh.
  upload_to_huggingface`); in **Link** mode it's never created, so a locked field would
  point GBIF at a URL that 404s, with no error visible anywhere in the wizard. The field
  now only locks/prefills when Hugging Face Hub is actually publishing in Mirror mode —
  otherwise it behaves exactly like GBIF standalone (no Hugging Face Hub in the run):
  unlocked, with a note that a separate, already-public archive URL must be provided by
  hand.
- Web: GBIF's own registration (`publish_orchestrator._lock_one`) read `metadata.json`
  from the publish task's ORIGINAL input directory, regardless of whether an earlier repo
  in the same run (typically Hugging Face Hub, in Mirror mode) had just updated its
  `homepage` field to its own real dataset URL — so GBIF's Registry entry ended up with a
  stale or missing `homepage` even when the run set a real one. Now reads from this
  repo's own input directory as of its actual turn in the chain, same as every other
  repo already does.
- Web: publishing Hugging Face Hub and GBIF together only worked correctly (predictable
  archive URL, correct `homepage` — see above) when Hugging Face Hub published first; the
  wizard's own `toggleRepo` already enforces this order client-side, but `POST
  /api/publish/start` accepted any order, so a request bypassing the wizard UI could
  silently end up with a stale/wrong GBIF registration. Now rejected with a 400 if GBIF is
  listed before Hugging Face Hub in `repos`.
- CLI/Web: `common.validate_camtrap_dp` silently auto-adds a missing `datapackage.json`
  `"profile"` field wherever it validates a local copy this project actually controls
  (Trapper, Local Directory, or a Public URL source's own persisted copy) — correct there,
  since the patch lands in the exact file that later gets published. GBIF's own **Validate
  archive** check (`gbif.validate_camtrap_dp_archive`), however, downloads an externally
  hosted zip into a throwaway extraction it discards right after — patching that copy only
  "fixed" something nobody would ever see, silently reporting a URL as valid when the real,
  unpatched file (the one GBIF's own crawler will actually fetch) was still missing
  `"profile"`. It now raises instead whenever that field is missing there.

- CLI/Web: publishing a new version to an existing Hugging Face Hub dataset left the
  previous version's files that the new one no longer has (removed images, files this
  tool no longer generates) on `main` and inside the new version's tag. Each upload now
  replaces the repository's contents; earlier versions stay intact under their own tags.
  Its commit message also no longer says "Camtrap DP" for every product type.
- Web: resuming a session interrupted while a repository was being published
  (released/tagged) re-prepared and re-uploaded that repository from scratch.
- CLI/Web: the Zenodo/B2SHARE README of a YOLO dataset said `yolo.zip` only held
  `data.yaml` and `images/` — it also holds `labels/`.

### Changed
- Web: **Browse** on the "Local directory" source (Camtrap DP and AI dataset) opens the
  operating system's own folder dialog (zenity/kdialog on Linux, Finder on macOS, the Windows
  folder dialog) instead of the in-page browser, which stays as the fallback on a machine that
  can't open one.
- Web: on the settings page, HuggingFace Hub, Zenodo, B2SHARE and GBIF are grouped under a
  single **Repositories** section — one card each (⚙️ opens its form), and the Organizations
  section uses the same card layout.
- Web: **S3 image hosting** now holds several named remotes, listed as cards on the settings
  page (⚙️ to edit one, **+** to add one, with a *Test connection* button) instead of a single
  connection. The wizard's "Upload images to a public repository?" step just picks one of
  them. An existing single-connection `[S3]` section in `settings.toml` is migrated to the
  first remote on its own; `S3_ACCESS_KEY`/`S3_SECRET_KEY` are now only the fallback for a
  remote with no keys of its own.
- CLI/Web: the repository is now a single project, laid out like wildintel-zooniverse —
  one `pyproject.toml`, the Python code in `src/wildintel_publisher/{core,cli,web}`, the
  web wizard in `frontend/`. For developers: the `cli.py` and `webcli.py` management
  scripts are replaced by `wpcli` (`uv run wpcli --help`: `dev`, `test`, `docs`,
  `backend`, `frontend`, `package`), and the web backend is installed with the CLI.
- Web: restrict the Camtrap DP wizard to Hugging Face Hub and GBIF only (Zenodo and
  B2SHARE remain available for Camtrap DP via the CLI).
- Web: GBIF is now mandatory for Camtrap DP in the wizard — pre-selected and not
  deselectable, the same mechanism Software Application's own Zenodo already uses, so a
  Camtrap DP dataset always ends up registered with GBIF. Hugging Face Hub stays optional
  alongside it (GBIF registers standalone, with a manually-provided archive URL, when
  it's the only repository selected).
- Web: Zenodo is now mandatory for AI Dataset too, pre-selected and not deselectable —
  same mechanism, and same reasoning, as Software Application's own Zenodo: its DOI is
  always the one used to cite the dataset. Hugging Face Hub and B2SHARE both stay optional
  alongside it.
- Web: show each successfully published repository's real URL in the wizard's publish
  progress/summary screens, and let a partial failure retry only the repositories that
  didn't finish, instead of re-running the whole selection (which could otherwise fail a
  retry outright for an already-tagged/released Hugging Face Hub repo).
- Web: let the user go Back while configuring repositories one at a time (e.g. from
  "Configure GBIF" to "Configure Hugging Face Hub") without losing what was already typed
  — previously the only way back was reloading the whole wizard. The GBIF form also warns
  when Hugging Face Hub is scheduled to publish later in the same run, since its archive
  URL won't actually exist yet, so **Validate archive** failing at that point doesn't read
  as something being misconfigured.
- Web: temporarily narrow the wizard to a single, thoroughly-tested flow — Camtrap DP
  (AI Dataset/Software Application marked "Coming soon") published to Hugging Face Hub
  and GBIF only (Zenodo/B2SHARE marked "Coming soon" too, for every product type). All
  four are still fully implemented and available via the CLI; this only trims what the
  wizard currently offers.
- Web: when both Hugging Face Hub and GBIF are selected, Hugging Face Hub always
  publishes first (no longer manually reorderable for this pair) and GBIF's Archive URL
  becomes read-only, fixed to Hugging Face Hub's own `camtrapdp-remote.zip` — there's no
  other valid value once both are picked together. When GBIF is selected on its own, its
  form now explains that the locally fetched copy (from "Where is it located?") was only
  used for metadata, and the Archive URL must point to a separate, already-public copy.
- CLI/Web: `camtrapdp-remote.zip` is now generated (and uploaded) for every Hugging Face
  Hub publish of a Camtrap DP package, in both **Mirror** and **Link** mode — previously
  only Mirror mode produced it, so GBIF's Archive URL only auto-filled/locked in that
  case. The zip file itself lives at a permanent Hugging Face Hub URL regardless of mode;
  only its own `media.csv`'s `filePath` entries differ (real Hugging Face Hub URLs in
  Mirror, whatever the original source gave it in Link) — a separate, lesser concern from
  the archive itself existing and being fetchable by GBIF's crawler. The wizard's own
  Archive URL auto-fill/lock now applies whenever Hugging Face Hub is selected at all, no
  longer conditional on its publishing mode.
- CLI: `zenodo prepare`/`b2share prepare` now default `--self-contained` to enabled
  (mirror) for Camtrap DP whenever `--hfh-repo-id` isn't also given, instead of leaving
  `media.csv` untouched (Plain mode) — pass `--no-self-contained` explicitly for the old
  behavior. Other product types (e.g. AI Dataset/Software Application) are unaffected,
  still defaulting to disabled.
- Web: Zenodo and B2SHARE are now selectable for Camtrap DP in the wizard too, alongside
  Hugging Face Hub and GBIF (reversing the earlier "restrict the Camtrap DP wizard to
  Hugging Face Hub and GBIF only" entry above) — the backend already fully supported this
  combination; only the wizard's own repository picker was narrower. GBIF's Archive URL
  still only auto-fills/locks from Hugging Face Hub (its user-chosen repository name is
  known upfront, unlike Zenodo/B2SHARE's own deposition/record id, only assigned once
  they actually upload) — selecting Zenodo/B2SHARE without Hugging Face Hub leaves the
  field blank and editable, with a note explaining why and pointing at registering GBIF
  in a separate run afterward instead.
- Web: the Zenodo/B2SHARE forms now also expose the CLI's own `--fit-archive-size`/
  `--max-zip-file`/`--min-image-edge` (see the "resize images to fit Zenodo/B2SHARE's own
  per-file upload cap" entry above) as a checkbox + two fields, shown only for Camtrap DP
  in **Mirror** mode — resizing was already happening by default even from the web app
  (the backend always defaulted to it regardless of UI), but there was previously no way
  to see, disable, or tune it from the wizard itself.

- CLI/Web: the organizations offered as publisher/rights holder (and as GBIF's publishing
  organization) moved from `settings.toml`'s `[[CAMTRAPDP.organizations]]` to
  `[[PRODUCT.organizations]]`, shared by every product type. An existing
  `[[CAMTRAPDP.organizations]]` list keeps being read as before.
- CLI/Web: Mirror and Link are now the same for YOLO — the whole dataset (`data.yaml`,
  `images/`, `labels/`) is always published: loose on Hugging Face Hub, bundled into
  `yolo.zip` on Zenodo/B2SHARE. The wizard no longer offers the choice for it, and Hugging
  Face Hub no longer gets a duplicate `yolo-local.zip`.
- Web: for every product type except Camtrap DP, Hugging Face Hub now always cites
  Zenodo's DOI as primary (B2SHARE's without Zenodo), without asking.
- Web: the "Sync DOI/PID to Hugging Face Hub" forms on the final screen now only show up
  when Hugging Face Hub isn't part of the same run — when it is, the DOI/PID is already
  cross-referenced automatically before its version is tagged.
- Web: each repository's output folder is now filled right after the DOI cross-referencing
  step, before any repository is locked, and its build folder, the copy handed to the
  next repository and the shared media cache are deleted right after — a session no
  longer keeps every repository's full copy of the images until the very end.
- CLI/Web: the YOLO README on Hugging Face Hub no longer has a "Hugging Face repository"
  section.
- Web: `wildintel-publisher-web dev` now also reloads on changes to the
  `wildintel_publisher` package, not just the web backend itself.

## Released

**Note:** The information in past release notes may have been superseded by newer releases.
Please refer to the latest release for the most up-to-date information.
