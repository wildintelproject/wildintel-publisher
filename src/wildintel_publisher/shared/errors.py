"""What the app refuses or cannot do, by kind of error, so that whoever catches one can tell them apart.

Plain Python: domains, use cases and adapters raise these, and the entry points turn them into their answers (see
`entrypoints/api/problems.py`). The message of each one is written for the person.

Each one is also the built-in error it stands for (`RuntimeError`, or `ValueError` for a value or a credential), so code
that catches those goes on working.
"""
from __future__ import annotations


class PublisherError(Exception):
    """The base of the errors of the app."""


class InvalidProduct(PublisherError, RuntimeError):
    """The product does not validate: a file missing, malformed or without what publishing needs."""


class LimitExceeded(PublisherError, RuntimeError):
    """The product is over a limit of the repository."""


class NotAccepted(PublisherError, RuntimeError):
    """The repository does not take this kind of product."""


class NotPrepared(PublisherError, RuntimeError):
    """A step is missing before this one: there is nothing prepared, uploaded or kept to go on from."""


class AlreadyPublished(PublisherError, RuntimeError):
    """What is already published cannot be changed."""


class AlreadyRunning(PublisherError, RuntimeError):
    """The same work is going on already."""


class InvalidRequest(PublisherError, RuntimeError):
    """What was asked cannot be done as asked: an address, a name or an option is not valid."""


class InvalidValue(PublisherError, ValueError):
    """A value given is not valid."""


class NotConfigured(PublisherError, RuntimeError):
    """The settings lack something this needs."""


class MissingCredentials(PublisherError, ValueError):
    """No token or password was given, nor is one saved."""


class BadCredentials(PublisherError, ValueError):
    """The token, key or password was refused."""


class RepositoryError(PublisherError, RuntimeError):
    """A repository refused, failed or answered something unexpected."""


class SourceError(PublisherError, RuntimeError):
    """A source (Trapper, a URL, git) could not give the product."""


class SourceForbidden(SourceError):
    """The source knows the user, but does not let them have this."""


class SourceNotFound(SourceError):
    """The source has no such thing."""


class SourceUnreachable(SourceError):
    """The source did not answer: no connection."""


class SourceTimeout(SourceError):
    """The source took too long to answer."""


class NotEnoughSpace(PublisherError, RuntimeError):
    """The disk has no room for what is about to be written."""
