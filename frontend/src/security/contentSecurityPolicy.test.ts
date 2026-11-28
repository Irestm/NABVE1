import { describe, expect, it } from "vitest";
import {
  PRODUCTION_CONTENT_SECURITY_POLICY,
  PRODUCTION_CSP_DIRECTIVES,
  serializeContentSecurityPolicy,
} from "./contentSecurityPolicy";

describe("serializeContentSecurityPolicy", () => {
  it("joins directives and sources", () => {
    expect(serializeContentSecurityPolicy({ "default-src": ["'self'"], "img-src": ["data:", "blob:"] })).toBe(
      "default-src 'self'; img-src data: blob:",
    );
  });
});

describe("PRODUCTION_CONTENT_SECURITY_POLICY", () => {
  it("never allows eval or inline scripts", () => {
    expect(PRODUCTION_CONTENT_SECURITY_POLICY).not.toContain("unsafe-eval");
    expect(PRODUCTION_CSP_DIRECTIVES["script-src"]).not.toContain("'unsafe-inline'");
  });

  it("allows the local backend over http and ws", () => {
    expect(PRODUCTION_CSP_DIRECTIVES["connect-src"]).toEqual(
      expect.arrayContaining(["'self'", "http://127.0.0.1:8756", "ws://127.0.0.1:8756"]),
    );
  });

  it("blocks plugins and frames", () => {
    expect(PRODUCTION_CSP_DIRECTIVES["object-src"]).toEqual(["'none'"]);
    expect(PRODUCTION_CSP_DIRECTIVES["frame-src"]).toEqual(["'none'"]);
  });
});
