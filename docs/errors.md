# API errors

The web API answers every error as a problem detail
([RFC 9457](https://www.rfc-editor.org/rfc/rfc9457)), `application/problem+json`:

```json
{
  "type": "https://wildintelproject.github.io/wildintel-publisher/latest/errors/#not-prepared",
  "title": "A step is missing",
  "status": 400,
  "detail": "zenodo_record.json not found — run 'zenodo upload' before 'zenodo release'.",
  "instance": "/api/zenodo/release"
}
```

`detail` says what happened, in words for a person. `type` is the kind of error, one of the entries below, or
`about:blank` when it has none of its own.

## invalid-product

The product does not validate: a file is missing, malformed or lacks what publishing needs.

## limit-exceeded

The product is over a limit of the repository, such as the size of a file or of a record.

## not-accepted

The repository does not take this kind of product.

## not-prepared

A step is missing before this one: there is nothing prepared, uploaded or kept to go on from.

## already-published

What is already published cannot be changed.

## already-running

The publication or download asked to start, resume or discard is going on already. Wait for it to finish; a publication
can also be stopped.

## invalid-value

A value or an address given is not valid.

## not-configured

The settings lack something this needs.

## missing-credentials

No token or password was given, nor is one saved.

## bad-credentials

The token, key or password was refused.

## repository-failed

A repository refused, failed or answered something unexpected.

## source-failed

A source (Trapper, a URL, git) could not give the product.

## not-enough-space

The disk has no room for what a zip holds. Nothing is extracted; free some space and try again.

## report-refused

The report asked for can't be had.

## backup-refused

The backup cannot be read or restored: it is not one, it is damaged or of a newer version, or part of it is not valid.
Nothing is left changed, unless the message says some changes could not be undone.

## unknown-session

There is no such session.

## no-folder-picker

This computer has no folder picker to open.

## invalid-request

The request does not match what the address takes. `errors` says which fields are wrong.

## server-error

The app failed. Its log says what happened.

## wrong-host

The request names another computer in its `Host` header. The app answers only to `127.0.0.1`, `localhost` and `[::1]`; another name can be
added with the `WILDINTEL_PUBLISHER_WEB_ALLOWED_HOSTS` variable.

## wrong-origin

A request that may change something comes from a page that is not the app's: its `Origin` is another one.

## not-same-origin

A request that may change something is said by the browser (`Sec-Fetch-Site`) to come from another
origin, such as a page served on another port of this computer.

## not-opened-by-the-app

The page was not opened by the app, or the app has been started again since. Close it and open the app again, or open the address the app
printed when it started.
