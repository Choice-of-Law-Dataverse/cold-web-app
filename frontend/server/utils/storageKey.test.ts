import { describe, expect, it } from "vitest";
import { resolveStorageKey } from "./storageKey";

const BUCKET = "coldnocodb";
const KEY = "nc/uploads/noco/base/table/field/CD-GBR-1220_c4FFw.pdf";

describe("resolveStorageKey", () => {
  it("keeps a path that is already an object key", () => {
    expect(resolveStorageKey(KEY, BUCKET)).toBe(KEY);
  });

  it("drops the bucket name NocoDB puts before the key of a large file", () => {
    expect(resolveStorageKey(`${BUCKET}/${KEY}`, BUCKET)).toBe(KEY);
  });

  it("rejects paths outside the uploads folder", () => {
    expect(resolveStorageKey("private/file.pdf", BUCKET)).toBeNull();
    expect(resolveStorageKey(`${BUCKET}/private/file.pdf`, BUCKET)).toBeNull();
  });

  it("rejects another bucket's name", () => {
    expect(resolveStorageKey(`other/${KEY}`, BUCKET)).toBeNull();
  });

  it("drops the bucket name only once", () => {
    expect(resolveStorageKey(`${BUCKET}/${BUCKET}/${KEY}`, BUCKET)).toBeNull();
  });

  it("rejects a bucket-prefixed path when no bucket is configured", () => {
    expect(resolveStorageKey(`${BUCKET}/${KEY}`, undefined)).toBeNull();
    expect(resolveStorageKey(`undefined/${KEY}`, undefined)).toBeNull();
  });
});
