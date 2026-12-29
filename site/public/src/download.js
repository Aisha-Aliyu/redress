// Gets the file of the model once, and keeps it in the browser for the next visit.

const TRIES = 6;

/**
 * @param {string} address
 * @param {number} from how many bytes are here already
 * @param {(part: Uint8Array<ArrayBuffer>) => void} onPart
 */
async function ask(address, from, onPart) {
  // After a lost connection, only the rest has to come.
  const isRest = from > 0;
  const answer = await fetch(address, isRest ? { headers: { Range: `bytes=${from}-` } } : {});
  if (answer.status !== (isRest ? 206 : 200) || answer.body === null)
    throw new Error(`The server answered with ${answer.status}.`);
  const reader = answer.body.getReader();
  for (let part = await reader.read(); !part.done; part = await reader.read()) onPart(part.value);
}

/**
 * @param {{ address: string, bytes: number }} file
 * @param {(loaded: number) => void} onProgress
 */
export async function download({ address, bytes }, onProgress) {
  // Some private windows have no cache. Then the file has to come again next time.
  const cache = await globalThis.caches?.open("redress").catch(() => undefined);
  const known = await cache?.match(address);
  if (known !== undefined) return known.blob();
  // An older version of the model would only take up space.
  for (const { url } of (await cache?.keys()) ?? []) await cache?.delete(url);
  /** @type {BlobPart[]} */
  const parts = [];
  let loaded = 0;
  // How many times in a row nothing came. A slow connection may break as often as it wants.
  let failures = 0;
  while (loaded < bytes) {
    const before = loaded;
    /** @type {unknown} */
    let problem = new Error("The server stopped in the middle of the file.");
    try {
      await ask(address, loaded, (part) => {
        parts.push(part);
        loaded += part.length;
        onProgress(loaded);
      });
    } catch (error) {
      problem = error;
    }
    if (loaded >= bytes) break;
    failures = loaded > before ? 1 : failures + 1;
    if (failures === TRIES) throw problem;
    await new Promise((resolve) => setTimeout(resolve, 1000 * failures));
  }
  if (loaded !== bytes) throw new Error(`The file has ${loaded} bytes instead of ${bytes}.`);
  const model = new Blob(parts);
  // Without room for it, the model still works.
  await cache?.put(address, new Response(model)).catch(() => {});
  return model;
}
