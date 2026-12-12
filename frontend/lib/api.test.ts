import { describe, expect, it } from "vitest";
import { resolveApiUrl } from "./api";

describe("resolveApiUrl", () => {
  it("uses same origin in production when unset", () => {
    expect(resolveApiUrl(undefined, "production")).toBe("");
    expect(resolveApiUrl("", "production")).toBe("");
    expect(resolveApiUrl("  ", "production")).toBe("");
  });
  it("defaults to localhost Django in development", () => {
    expect(resolveApiUrl(undefined, "development")).toBe("http://localhost:8000");
    expect(resolveApiUrl("", "test")).toBe("http://localhost:8000");
  });
  it("explicit override wins and trailing slash is stripped", () => {
    expect(resolveApiUrl("https://api.example.com/", "production")).toBe("https://api.example.com");
    expect(resolveApiUrl("http://localhost:9000", "development")).toBe("http://localhost:9000");
  });
});
