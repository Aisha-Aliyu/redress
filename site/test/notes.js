/**
 * On GitHub, a test that fails becomes a note on the pull request, so nobody has to search the log.
 * https://docs.github.com/actions/reference/workflow-commands-for-github-actions
 * @param {AsyncIterable<{ type: string, data: any }>} events
 */
export default async function* notes(events) {
  for await (const { type, data } of events) {
    const error = data?.details?.error;
    // A file fails when one of its tests does. That test has its own note.
    if (type !== "test:fail" || error?.failureType === "subtestsFailed") continue;
    const file = pack(String(data.file).replace(/^.*\/(?=site\/)/, ""));
    const what = error?.cause?.stack ?? error?.cause ?? error;
    const place = `file=${file},line=${data.line ?? 1},title=${pack(data.name)}`;
    yield `::error ${place}::${pack(what, /[%\r\n]/g)}\n`;
  }
}

/** @param {unknown} text */
const pack = (text, signs = /[%\r\n:,]/g) =>
  String(text).replace(signs, (it) => encodeURIComponent(it));
