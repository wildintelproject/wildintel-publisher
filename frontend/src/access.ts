// The API answers only the browser the app opened (see web/access.py in the backend). Apart from api.ts, so that
// a test that fakes the API keeps these.

/** The window event sent when the API refuses this page. */
export const ACCESS_REFUSED = 'wildintel-access-refused'

/** Whether a problem (RFC 9457) says so: by its kind, as a repository's refused token is a 401 too. */
export function isNotOpenedByTheApp(problem: { type?: unknown }): boolean {
  return typeof problem.type === 'string' && problem.type.endsWith('#not-opened-by-the-app')
}
