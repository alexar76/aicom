// node:fs/promises for the bundle: WARDEN's approver.ts reads key files for its CLI, which the scan never runs.
// The sandbox has no file system to offer; these exist only so the import resolves (see node-shims.js).
function unavailable(name) {
  return async () => { throw new Error(`${name} is not available in the HESTIA sandbox`); };
}
export const open = /* @__PURE__ */ unavailable("open");
export const readFile = /* @__PURE__ */ unavailable("readFile");
export const stat = /* @__PURE__ */ unavailable("stat");
