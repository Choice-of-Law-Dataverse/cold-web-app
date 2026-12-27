const UPLOADS_PREFIX = "nc/uploads/";

/**
 * Returns the R2 object key for a storage path, or null when the path is
 * outside the NocoDB uploads folder.
 *
 * NocoDB saves the link of a file over 5 MB, which it uploads in parts, with
 * the bucket name at the start of the path instead of in the hostname. The
 * object key never contains the bucket, so that prefix is dropped.
 */
export function resolveStorageKey(
  path: string,
  bucketName: string | undefined,
): string | null {
  const bucketPrefix = `${bucketName}/`;
  const key =
    bucketName && path.startsWith(bucketPrefix)
      ? path.slice(bucketPrefix.length)
      : path;

  return key.startsWith(UPLOADS_PREFIX) ? key : null;
}
