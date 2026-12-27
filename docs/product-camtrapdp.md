# Camtrap DP

This guide describes the **Camtrap DP** product type — a camera-trap data package — what it is, how it is laid out, the metadata
that describes it, and what gets published. See the [Publishing Guide](publishing-guide.md) (plus the per-repository guides it
links to) for how the publishing process itself works.

---

## 1. What is Camtrap DP

[Camtrap DP](https://camtrap-dp.tdwg.org/) (Camera Trap Data Package) is a community
data exchange standard for structuring and sharing camera-trap data, maintained under
[Frictionless Data](https://frictionlessdata.io/) and the
[TDWG](https://www.tdwg.org/) biodiversity-informatics community. It describes camera
deployments, the media (images/videos) they captured, and the observations
(species/individual identifications) derived from that media, as a small set of
tabular files tied together by one JSON metadata descriptor.

A Camtrap DP package can be given to the app in one of four ways: fetched from a [Trapper](https://gitlab.com/trapper-project/trapper)
classification project (the platform researchers use to manage camera-trap deployments
and classify the media they capture — an export of a given project, optionally scoped
to a single deployment, is generated, downloaded, and extracted locally), fetched from an
[Agouti](https://www.agouti.eu/) project (its whole export), pointed at an already-local directory, or fetched from a **public URL** to a zip archive of an
already-published Camtrap DP (downloaded and validated against the official schema the
same way a real publish would validate it — useful when re-registering an
already-hosted package with [GBIF](publishing-gbif.md), since the same URL used to fetch
it is then directly reusable as GBIF's own `--archive-url`, already confirmed public and
valid).

When fetching from Trapper, the generated package can also **include events** —
event-level (aggregated) observations, on top of the media-level ones already included,
requiring sequences to have been generated for that project. Trapper's own API defaults
this off; wildintel-publisher always sends it explicitly, defaulting it **on** instead
(`--include-events`/`--no-include-events` on `trapper download`; a checkbox, checked by
default, once a deployment is selected in the web wizard's Trapper source form).

!!! note "The source is never modified"
    Whichever way a package is given, your original is never modified: rounding coordinates or replacing ids is done on a copy
    (see [3.3](#33-preprocessing)), and the images stay where they are.

---

## 2. Raw package layout

A Camtrap DP package is four files at the root of a directory (the images, if they travel with it, are in an `images/` folder beside them):

```
.
├── datapackage.json    ← metadata descriptor (title, license, contributors, resource schemas)
├── deployments.csv     ← one row per camera deployment (location, start/end dates)
├── media.csv           ← one row per media file (deployment, timestamp, filePath, filePublic)
└── observations.csv    ← one row per observation (media/deployment reference, taxonomic id)
```

The original archive Trapper generated is kept alongside the extracted files, and any
compressed table Trapper delivered is transparently decompressed.

### Private media

Not every row in `media.csv` is meant to be published: `filePublic` marks whether a
given media file may be shared publicly (e.g. camera-trap images sometimes capture
people, and Trapper's own privacy rules decide whether a given file counts as public).
The publishing process filters `media.csv` down to public rows only, and drops any
observation that referenced a now-removed media file — private media never leaves your
machine.

### `filePath` — a one-shot token URL, or already local

`media.csv`'s `filePath`, as delivered by Trapper, is a temporary, one-time-use signed
URL — it resolves once (or for a limited time) and then expires. This is why the
publishing process rewrites it before publishing anywhere permanent — to a predictable
Hugging Face Hub URL, to a self-contained bundle with a relative path, or, for a quick,
throwaway local inspection rather than anything meant to stay citable, left as-is — see
[Publishing modes](publishing-guide.md#publishing-modes) in the Publishing Guide.

An already-local, self-contained Camtrap DP package (the standard's own alternative to
an absolute URL) instead has `filePath` values as paths *relative to the package
itself* — e.g. `images/<file>.jpg`, resolving against a sibling `images/` folder next to
`datapackage.json` (the same convention this project's own `camtrapdp-local.zip`
generates — see this repository's own `examples/camtrapdp/basic/` for a working example you
can give as a folder to the source step). Publishing in mirror mode picks either one up
transparently — an absolute `http(s)://` URL is downloaded, anything else is copied
straight from the local package.

---

## 3. Metadata

### 3.1 The `datapackage.json` file

`datapackage.json` is the descriptor of the package: its title, description, version, license, contributors and the schemas of the
three tables. The app reads from it the fields every product needs (see [3.2](#32-the-fields-the-app-reads)) and publishes the
file with a `wildintelPublisher` block when a step changed the data (see
[3.4](#34-what-the-published-package-says-it-went-through)). If the descriptor misses something required, the web app asks for it
and a command-line run stops.

### 3.2 The fields the app reads

Before a Camtrap DP package can be published anywhere, it is given a common description — the same envelope every product type
carries, regardless of its own underlying format:

| Description field | Derived from |
|---|---|
| Title, description, version, homepage | `datapackage.json`'s own fields |
| License (id, name, URL) | the first real entry of `datapackage.json`'s `licenses` (Trapper's placeholders, such as `private`, are skipped); a different license for the media stays in the `datapackage.json` |
| Authors (name, affiliation) | `datapackage.json`'s contributors with the role `principalInvestigator`, `contributor` or none; the *title* is the name, the *organization* the affiliation |

Title, description, version, license and authors are **required**. The *Name* (a short, url-usable name of the package) is edited with them in the
web app, and a WildINTEL attribution paragraph is always appended to the description when the package is published.

The title of a contributor is one text, so an author is written as an *entity* (in `CITATION.cff` and in B2SHARE) unless the contributor says
who it is: a contributor can carry `givenName` and `familyName`, the properties Data Package v2 gives its contributors, and with both an
author is a *person*, with its given names and its family names told apart. One of the two alone is not used. The name is not split by
guessing, because `Ana María López Pérez` cannot be told apart from a title. The web app asks for the two ([3.2 of its guide](guide-web-camtrapdp.md#32-review-the-metadata));
on the command line they are written in the contributor.

### 3.3 Preprocessing

Two optional steps change the data. Both are **product-level**: they are applied once, when `metadata.json` is generated, so that
every repository inherits the result.

#### Coordinate anonymization

`deployments.csv`'s `latitude`/`longitude` are exact GPS coordinates by default — fine
for most datasets, but a real concern for sensitive sites (poaching risk, protected
species, private land). An optional **anonymize coordinates** setting rounds every
deployment's coordinates to a fixed number of decimal places (2 by default, ≈ 1.1 km
at the equator) — deliberately deterministic rather than a random offset, so the same
deployment ends up with identical rounded coordinates on every repository it's
published to.

This is a **product-level preprocessing step**, applied once — as part of
[generating `metadata.json`](publishing-guide.md) (the common description of the product, not to be confused with its `datapackage.json`), right after the raw package is
obtained, on the working copy (see [the original is never changed](#the-original-is-never-changed)) — rather than something each repository's own
prepare step decides independently. Every repository that later prepares its own
export from that same `--input-dir` (directly, or chained from another repository's
own already-prepared output) inherits the already-anonymized coordinates
automatically, with nothing extra to pass at that point. In the web app's wizard, the
option is in [the review of the metadata](guide-web-camtrapdp.md#32-review-the-metadata) (step 3); on the CLI, it's
`--anonymize-coordinates`/`--coordinate-decimals` on `product generate-metadata`. It's
off by default — coordinates are published exactly as provided unless explicitly
enabled.

#### Media ID randomization

`media.csv`'s own `mediaID` sometimes carries whatever numbering convention the
original export used (e.g. sequential ids, or something derived from Trapper's own
internal id) — not a problem on its own, but not guaranteed to stay unique either, if
this data ever gets merged with another project's or repository's. An optional
**randomize media IDs** setting replaces every `mediaID` that isn't already a UUID with
a freshly generated one, and keeps `observations.csv`'s own `mediaID` references in
sync so the two tables stay linked.

Same shape as coordinate anonymization above — a **product-level preprocessing step**,
applied once as part of generating `metadata.json`, so every repository that later
prepares its own export inherits the already-randomized ids automatically. In the web
app's wizard, the option appears right below "Anonymize deployment coordinates" (the same place); on the CLI, it's `--randomize-media-ids` on `product generate-metadata`. It's off by
default, and safe to run more than once — a `mediaID` that's already a UUID is left
alone, so re-running it never changes an id a second time.

#### The original is never changed

Rounding coordinates and replacing ids cannot be undone, so they are never done on your original package:

- **Web app.** A folder or a zip given as the source is copied into the session first (the descriptor and the three tables; the images stay where they are), and
  everything is done on that copy.
- **Command line.** `product generate-metadata --work-dir <empty folder>` makes the copy for you: the descriptor and the three tables are copied, the
  images are *linked* (hard links, which take no space), and the options and `metadata.json` apply there. `--input-dir` is left
  byte for byte as it was, and every later command takes the work folder as its `--input-dir`. The folder must be empty and is never
  emptied for you, and it cannot be inside the package.
- Without `--work-dir`, `--anonymize-coordinates` and `--randomize-media-ids` are **refused** unless you add `--in-place`, which
  rewrites the tables of `--input-dir` with no copy of what they were.

### 3.4 What the published package says it went through

When a step changes the data, it says so in the `datapackage.json` it publishes, in a `wildintelPublisher` block (extra properties
pass the Camtrap DP schema):

```json
"wildintelPublisher": {
  "preprocessing": {
    "coordinates_rounded_decimals": 2,
    "media_ids_randomized": true,
    "media_id_domain": "trapper.example.org"
  }
}
```

Only what was actually done appears: rounding that touched no row, or ids that were UUIDs already, leave no entry.

---

## 4. Validation

The package is validated against the official Camtrap DP schema (with `frictionless`) when it is prepared. On top of that, the
checks below read the package and say what must be fixed before it is published.

`product publication-checks --input-dir <package>` (or `GET /api/product/publication-checks` in the web app) reads the
package and says what must be fixed before it is published. It changes nothing, and exits with an error if something is
wrong. The package is not checked against the Camtrap DP schema here: that is `frictionless`, which already runs when the
package is prepared. These are the things the schema does not say, and that make a publication fail later or mislead.

| Check | Severity | Why |
|---|---|---|
| An identifier (`deploymentID`, `mediaID`, `observationID`) given to more than one row | Error | GBIF refuses a dataset with repeated identifiers: it is the most usual cause of an ingestion that fails. |
| A `deploymentID` of media or observations that is not in `deployments.csv`; a `mediaID` of an observation not in `media.csv` | Error | The tables point to what does not exist. |
| Public media and no license with scope `media` | Error | Nobody is told what they may do with the images. A package with only private media does not need one. |
| No license with scope `data` | Warning | The same, for the data. |
| With `--public-urls`: a public media whose `filePath` is not an `http(s)` address, or that has a signature or token (`X-Amz-Signature`, `token`, `Expires`…) | Error | GBIF keeps only that address once it has read the package, and a signed one expires. |
| A public media without `fileMediatype` | Warning | The type of file it is served as is not known. |
| An observation by a `machine` without `classificationProbability` or without `classifiedBy` | Warning | An automatic classification must say how sure it was and which model made it. |
| With `--check-urls`: a sample of the public addresses (`--sample`, 20 by default, spread over the table) that cannot be reached, do not answer `200`, answer something that is not an image or a video (a web page), or are served as another type than `fileMediatype` | Error, or warning for the type | It goes to the network, so it is asked for. A `HEAD` is sent, and the first byte if the server does not answer to it. |

Use `--public-urls` once the images are hosted (see [5.1](#51-where-each-image-went-media_manifestjson)): before that, the addresses are still the temporary ones of Trapper.
In the web app these are the checks of the second part of the source step, with the same three levels as for the other products:
**Skip** does not run the check, **Warn** shows what it finds and lets you go on, and **Must pass** does not let you continue
while it fails. They are grouped by what they look at, and start at the level of their severity above: an error is *Must pass*
and a warning is *Warn*, except the public address of the images, which starts as *Warn* because it only matters for GBIF and the
step comes before you choose where to publish; the two that ask the network start as *Skip*.

| Check | Starts as | Findings it groups |
|---|---|---|
| No identifier is given twice | Must pass | repeated identifier |
| Every deployment that is referred to exists | Must pass | unknown `deploymentID` |
| Every media that is referred to exists | Must pass | unknown `mediaID` |
| The images have a license | Must pass | no license with scope `media` |
| The data have a license | Warn | no license with scope `data` |
| Public images have a public address | Warn | not an `http(s)` address; signed address |
| Public images say their type | Warn | no `fileMediatype` |
| Machine observations say how sure it was and which model | Warn | no `classificationProbability`; no `classifiedBy` |
| The addresses of the images answer | Skip | cannot be reached; not `200`; not an image or a video |
| The addresses are served as their type says | Skip | another type than `fileMediatype` |

---

## 5. What gets published

The public images and videos — whatever `media.csv` still lists after private media is filtered out — are part of what gets
published, alongside the four core files. Whether they travel as actual image files or stay a reference to wherever they already
live depends on the [publishing mode](publishing-guide.md#publishing-modes) used: they can be bundled into the publish itself,
left as a pointer to an existing Hugging Face Hub copy, or (for a quick, throwaway inspection only) left out entirely.

Publishing a Camtrap DP package generates, on top of its own files, a `README.md`, a machine-readable `CITATION.cff`, a `LICENSE`
file and a checksums manifest covering everything, so every published copy is self-describing and citable, independent of the
repository it ends up in. What each repository stores is in its own page (see [6](#6-where-it-can-be-published)).

The README names where the package comes from only if its `datapackage.json` says so, in `sources` (the title and the address of each
one); otherwise it says it was prepared with wildintel-publisher and nothing else. It names the license of the package, the first
real one of `licenses` (a placeholder such as `private` is skipped), as does `CITATION.cff` and the `LICENSE` file, and it lists the
others that the `datapackage.json` has with their scope, such as the license of the media (`CC-BY-4.0 (media)`). The citation is the
one of the dataset, so it has a single license.

### 5.1 Where each image went: `media_manifest.json`

When the public images are uploaded to a bucket (see the `s3` module), a `media_manifest.json` is written beside
`media.csv` and published loose beside the package, with the README. For each public media it keeps:

- `media_id` and `file_name`;
- `source`: where the image came from, **without the query**, as the token Trapper puts in it is not to be kept in a public record;
- `public_url`, and the `sha1` (the key of the object in the bucket) and `sha256` of its content;
- `status`: `uploaded`, `duplicate` (the same bytes as another image, stored once), `failed` (with its `reason`) or `missing`.

It is enough to tell what was already copied, to repeat a publication and to check later that what is hosted is what was
published. A dry run writes none. The images are hosted by content, so two versions of a package that share an image share
the object: the address of an image already published does not change.

---

## 6. Where it can be published

| Repository | Availability | Guide |
|---|---|---|
| **Hugging Face Hub** | ✅ Available | [What gets stored on Hugging Face Hub](publishing-hfh-camtrapdp.md) |
| **Zenodo** | ✅ Available | [What gets stored in Zenodo](publishing-zenodo-camtrapdp.md) |
| **B2SHARE (EUDAT)** 🇪🇺 | ✅ Available | [What gets stored in B2SHARE](publishing-b2share-camtrapdp.md) |
| **GBIF** | ✅ Available (registration only, no upload) | [Publishing to GBIF](publishing-gbif.md) |

Camtrap DP, being a biodiversity data standard, is the one product type that reaches every repository this tool supports, including
GBIF — which doesn't host the package itself, just registers wherever you've already published it. See
[Products](products.md#where-products-can-be-published) for how this compares to the other product types.

---

## References

- [Camtrap DP](https://camtrap-dp.tdwg.org/) and its [data model](https://camtrap-dp.tdwg.org/data/): the tables, the `filePublic`, `fileMediatype`, `classificationMethod` and `classificationProbability` fields, and the license scopes.
- [GBIF: Camtrap DP publishing guide](https://docs.gbif.org/camera-trap-guide/en/): public `http(s)` addresses of the media, and the identifiers that must not repeat.
- [Frictionless Data: Data Package](https://specs.frictionlessdata.io/data-package/): the schema the package is validated with.
- [RFC 9110, HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `HEAD`, status codes and `Content-Type`, as used to ask an address.
- [Amazon S3 signed URLs](https://docs.aws.amazon.com/AmazonS3/latest/userguide/ShareObjectPreSignedURL.html): why an address with `X-Amz-Signature` expires and is not a public one.
- [Git objects](https://git-scm.com/book/en/v2/Git-Internals-Git-Objects): the way an image is named by the SHA-1 of its content.
- [Data Package: the descriptor](https://specs.frictionlessdata.io/data-package/#descriptor): it may carry properties of its own, which is where `wildintelPublisher` lives.
- [Data Package v2: contributors](https://datapackage.org/standard/data-package/#contributors): the `givenName` and `familyName` of a contributor.

