# Web App User Guide — GBIF

!!! note
    See [Publishing to GBIF](publishing-gbif.md) for what this repository is: unlike
    Hugging Face Hub, Zenodo, and B2SHARE, it never hosts a copy of the package — it only
    registers, in its Registry, a dataset whose endpoint points at a URL where the
    Camtrap DP is already publicly hosted. GBIF is **mandatory** for Camtrap DP in the
    wizard — pre-selected and not deselectable, so this configuration step always comes
    up; Hugging Face Hub stays optional alongside it, and always publishes first when
    both are selected (no manual reordering for this pair).

Every time you publish a Camtrap DP to GBIF, a page similar to this one appears, asking
you to fill in the following fields:

![Configure GBIF](img/web/gbif-configure.png)

## Fields

- **Archive URL** — the public URL where the Camtrap DP is already hosted; GBIF will
  crawl it from there. **Must point to `camtrapdp-remote.zip`** — GBIF's `CAMTRAP_DP`
  crawler downloads whatever's at this URL and decompresses it itself, so a bare
  `datapackage.json` downloads fine but then fails to decompress, silently, with nothing
  ever crawled; `camtrapdp-local.zip` *is* a real zip, but its `media.csv` uses paths
  relative to a sibling `images/` folder, meaningless once GBIF extracts it in isolation.
  `camtrapdp-remote.zip` is built specifically for this, and generated regardless of
  whether Hugging Face Hub publishes in **Mirror** or **Link** mode — its `media.csv`
  points at real Hugging Face Hub URLs in Mirror mode, or whatever the original source
  gave it in Link mode (see [Publishing to Hugging Face
  Hub](publishing-hfh-camtrapdp.md)); either way, the zip itself lives at a permanent
  Hugging Face Hub URL. Three cases:
    - **Hugging Face Hub is also selected**: this field is pre-filled *and locked*
      (read-only) to
      `https://huggingface.co/datasets/<repo>/resolve/main/camtrapdp-remote.zip`, derived
      from what you typed into the Hugging Face Hub form — there's no other valid value
      once both are selected together, so it can't be edited.
    - **Zenodo and/or B2SHARE are selected instead, no Hugging Face Hub**: both now also
      produce a Camtrap DP archive of their own usable here (see
      [Zenodo](publishing-zenodo-camtrapdp.md#keeping-camtrapdpzip-under-zenodos-own-size-limit)) —
      but unlike Hugging Face Hub's user-chosen repository name, their own deposition/
      record isn't assigned until they actually upload, so this field can't be
      auto-filled/locked from them the way it is from Hugging Face Hub. It's left empty
      and editable instead, with a note explaining this — either register GBIF in a
      separate run afterward, once you know the resulting URL from Zenodo's/B2SHARE's own
      result screen, or type it in by hand if you already know it (e.g. from an earlier
      publish).
    - **Otherwise** (no Hugging Face Hub/Zenodo/B2SHARE in this run at all): the field is
      empty and editable — type in the URL of a separate, already-public Camtrap DP
      archive yourself (e.g. hosted outside this tool, or from an earlier publish). Use
      **Validate archive** to check upfront that the URL really is a zip
      containing a valid Camtrap DP, before registering it with GBIF.
- **Environment** — **Sandbox** (`gbif-test.org`, testing — its own separate account) or
  **Production** (`gbif.org`).
- **Registry language** — ISO 639-2/T code the Registry API requires (defaults to
  `eng`).
- **Publishing organization UUID** / **Installation UUID** — both come from an
  organization endorsed by a GBIF Participant Node and an installation registered under
  it, created by hand at
  [gbif.org/become-a-publisher](https://www.gbif.org/become-a-publisher) (manual review,
  cannot be automated — see the [CLI User Guide](guide-cli.md#before-you-start) for the
  full process). Just want to smoke-test the sandbox first? GBIF's own shared demo
  organization/installation (shown filled in above) works with the demo login below.
- **GBIF username** / **GBIF password** — your gbif.org account (or gbif-test.org's, a
  separate account, for the sandbox). Sign up at
  [gbif.org/user/profile](https://www.gbif.org/user/profile). **Test credentials**
  verifies them immediately. Testing the sandbox only? GBIF publishes a shared demo
  login for exactly that — no signup needed: username `ws_client_demo`, password
  `Demo123` (pairs with the demo organization/installation above).

GBIF has no separate locking step — every registration (create or update) is immediately
live, so re-running it later (e.g. after publishing a new version elsewhere) is always
safe; it replaces the dataset's endpoint in place rather than creating a duplicate.

GBIF never *requests* a DOI on your behalf, but some organizations have their own
DataCite arrangement with GBIF that makes it auto-assign one on registration anyway
(entirely GBIF/organization-side, not something this tool controls or can predict). When
that happens, and Hugging Face Hub was published in the same run, its DOI is
automatically synced into Hugging Face Hub's `CITATION.cff` — no extra step needed. A
**Sync DOI** section only appears as a manual fallback for whenever GBIF was registered
standalone (without Hugging Face Hub in the same run). See the "When it's done" step of
the [walkthrough](guide-web-camtrapdp.md#9-when-it-is-done) for where this shows up once
publishing finishes.

## Hosting the archive in your own bucket

Above **Archive URL** the form can host the zip that GBIF reads in an S3 bucket of your own, instead of leaving it wherever another
repository puts it. It appears when a Camtrap DP is being published and shows:

- **No remote for archives saved:** a note to add one under **Settings → S3** with **Holds → The Camtrap DP zip that GBIF reads**. It has to
  be a different bucket from the one of the images; the images wizard does not offer it, and the archive is not hosted in an images bucket.
- **A remote saved:** pick it and press **Check** to build and check the zip without uploading anything: it says whether that version is
  hosted already, and what GBIF would refuse. **Host the archive** uploads it to `<prefix>/<name>/<version>/camtrapdp-remote.zip`, with the
  `name` and `version` of `datapackage.json`, and puts that address in **Archive URL**.

Once hosted, the address replaces the one Hugging Face Hub suggested (the field is no longer locked, and the warning that the file does
not exist yet is gone), and **Choose another address** undoes it. The address of a version never changes and a version is never
overwritten: if it is hosted already, raise the version of `datapackage.json`. If the images are not hosted yet (a public file path that
is not an address), nothing is uploaded and the form says which. In a simulation (dry run) the archive is only checked, and the address
it would have is used.

The same thing from the command line is `wildintel-publisher s3 publish-archive`; see [Publishing to GBIF](publishing-gbif.md#hosting-the-archive-in-your-own-s3-bucket).

## References

- [GBIF: Camtrap DP publishing guide](https://docs.gbif.org/camera-trap-guide/en/): what GBIF reads and the public addresses of the media.
- [Camtrap DP](https://camtrap-dp.tdwg.org/): the `name` and `version` the folder of the archive takes.
