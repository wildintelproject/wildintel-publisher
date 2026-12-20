"""The Pydantic schemas the API takes for publishing."""
from typing import Literal, Optional

from pydantic import BaseModel, Field

from wildintel_publisher.shared.environment import Environment
from wildintel_publisher.shared.output_mode import OutputMode

from wildintel_publisher.shared.answers import Answer, ExactAnswer


class RepoPublishConfig(BaseModel):
    """One repo's worth of already-collected configuration — the wizard
    gathers one of these per selected repo (see each PublishForm's
    onConfigured) before starting the actual multi-repo publish (see
    PublishAllRequest/PublishingService). hfh_repo_id is
    deliberately absent: in link mode it's resolved live, right before that
    repo's own turn to prepare/upload, from whatever the PREVIOUS repo in
    `repos` actually published (see PublishingService) — it
    can't be known ahead of time the way it could when each repo published
    fully on its own, one at a time.

    GBIF never uploads or hosts anything of its own — unlike hfh/zenodo/
    b2share it doesn't prepare a build directory, and archive_url must
    already point somewhere public (typically another repo in this same
    list, once it has published — the wizard prefills it from HFH's repo_id
    when available, see WizardPage's suggestedArchiveUrl)."""
    repo: Literal["hfh", "zenodo", "b2share", "gbif"]
    output_dir: Optional[str] = None
    token: Optional[str] = None
    mirror_images: bool = True
    output_mode: OutputMode = "prepared"
    # hfh-only
    repo_id: Optional[str] = None
    private: bool = True
    # zenodo/b2share
    environment: Optional[Environment] = None
    communities: Optional[str] = None  # zenodo
    community_id: Optional[str] = None  # b2share
    # zenodo-only — numeric id of an already-published Zenodo deposition to
    # create a proper linked NEW VERSION of (see
    # wildintel_publisher.modules.repositories.zenodo.infrastructure.ZenodoService.upload's own docstring),
    # instead of an unrelated fresh deposition. Only consulted the first
    # time (no zenodo_record.json yet under this repo's own output_dir).
    # None (the default) creates a brand new deposition, same as before this
    # field existed — see ZenodoPublishForm.tsx's own search button.
    existing_deposition_id: Optional[str] = None
    # b2share-only — id of an already-published B2SHARE record to create a
    # proper linked NEW VERSION of (see
    # wildintel_publisher.modules.repositories.b2share.infrastructure.B2ShareService.upload's own
    # docstring), instead of an unrelated fresh draft. Only consulted the
    # first time (no b2share_record.json yet under this repo's own
    # output_dir). None (the default) creates a brand new draft, same as
    # before this field existed — see B2SharePublishForm.tsx's own search
    # button.
    existing_record_id: Optional[str] = None
    # zenodo/b2share, Camtrap DP + mirror_images only — see
    # common.fit_images_to_size/zenodo.DEFAULT_MAX_ZIP_BYTES. Ignored (no-op)
    # for any other product type or publishing mode.
    fit_archive_size: bool = True
    max_zip_file: Optional[float] = None  # GiB — None means "the repo's own real cap"
    min_image_edge: int = 640
    # gbif-only — see GBIFService
    archive_url: Optional[str] = None
    publishing_organization_key: Optional[str] = None
    installation_key: Optional[str] = None
    registry_language: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None
    # UUID of an existing GBIF dataset to update — takes priority over
    # whatever output_dir's own gbif_linked_dataset_record.json remembers
    # (see GBIFService.register's own
    # docstring). None (the default) falls back to that file, or creates a
    # brand new dataset if there's nothing there either — see
    # GBIFPublishForm.tsx's own dataset-picker/search button.
    dataset_key: Optional[str] = None


class PublishAllRequest(BaseModel):
    """Publishes the same product to every repo in `repos`, in order:
    prepare+upload for ALL of them first, THEN a generic cross-repo DOI
    populate pass (see PublishingService.populate), and only THEN release/lock
    ALL of them — see PublishingService for the full flow."""
    input_dir: str
    # Where to actually read locally-referenced media (media.csv's filePath,
    # for entries that aren't a plain URL) from when preparing the FIRST
    # repo in `repos` — distinct from input_dir only for a local-directory
    # Camtrap DP source, where input_dir is itself just a working copy of
    # the small core files (see CamtrapSourceService.
    # resolve_local_camtrapdp_source) and the actual media still lives at
    # the original path the user picked. None for every other source type
    # (URL/Trapper/git), where input_dir already is that place.
    media_dir: Optional[str] = None
    version: Optional[str] = None
    timeout: Optional[int] = None
    repos: list[RepoPublishConfig]
    # Which repo's DOI HFH's own CITATION.cff should treat as primary, if
    # more than one is available (HFH never has one of its own — see
    # hfh.py's PROVIDES_DOI). Irrelevant if HFH isn't in `repos`, or if at
    # most one DOI ends up available.
    primary_doi_source: Optional[Literal["zenodo", "b2share"]] = None
    # If true, nothing is actually uploaded/created/released on any real
    # repository — see PublishingService's dry-run branches.
    # Zenodo/B2SHARE's DOI reservation is simulated (a synthetic doi/pid
    # written into their own record file) so the real PublishingService.populate()
    # cross-referencing step still has something real to work with. No
    # token/repo_id/community_id is required in this mode, and nothing gets
    # persisted to settings.toml.
    dry_run: bool = False
    # The session a prior Trapper/git/archive fetch or Local Directory
    # resolve (and, usually, preprocessing) already started (see
    # modules.sessions) — when given, start_publish_all_task reuses
    # that exact session_dir instead of minting a new one, so the fetched
    # source, the preprocessing choices, and this publish's own build dirs
    # all end up under the same folder. None only for a request that
    # predates this feature — behaves exactly as before in that case.
    session_task_id: Optional[str] = None


class ResumePublishRequest(BaseModel):
    """Resumes a publish session an earlier interrupted run left on disk
    (see PublishingService.resume) — the
    task_id comes from the URL path, not this body. `repos` must name the
    same repos, in the same order, as the original run; session.json never
    stores credentials (by design — see the module docstring), so `token`/
    `password` must always be re-supplied here. `version`/`timeout` apply
    only to whichever repos hadn't finished uploading yet — same meaning as
    PublishAllRequest's own fields; the frontend pre-fills them from the
    session's own summary."""
    repos: list[RepoPublishConfig]
    version: Optional[str] = None
    timeout: Optional[int] = None


class PreviousVersionRequest(BaseModel):
    """An identifier of an already published dataset."""
    repo: Literal["hfh", "zenodo", "b2share", "gbif"]
    # A repo_id ("owner/name") for Hugging Face Hub; a record id for Zenodo/B2SHARE; a dataset key (UUID) for GBIF — or,
    # for any of them, its URL or DOI.
    identifier: str = Field(min_length=1)


class PublishSessionAnswer(Answer):
    """A publication that was left unfinished, as its record says."""

    task_id: str | None = None


class PublicationStateAnswer(ExactAnswer):
    """What was done with a publication."""
    status: Literal["cancelling", "discarded"]


class RepoStatusAnswer(Answer):
    """Where one repository of a publication stands. "uploaded": its files are there but nothing is released yet."""

    status: Literal["pending", "running", "done", "error"]
    stage: Literal["", "preparing", "uploading", "uploaded", "finalizing", "finalized", "releasing", "done"] = ""
    error: str | None = None
    repo_url: str | None = None
    doi: str | None = None
    pid: str | None = None
    output_dir: str | None = None
    # GBIF only: None until tried.
    doi_synced_to_hfh: bool | None = None
    archive_repointed_to_tag: bool | None = None


class PublishStatusAnswer(Answer):
    """Where a publication stands, and each of its repositories."""

    status: Literal["running", "done", "error", "cancelled"]
    dry_run: bool | None = None
    repos: dict[str, RepoStatusAnswer] | None = None
    error: str | None = None
    created_at: str | None = None
    record_id: str | None = None
    record_error: str | None = None
