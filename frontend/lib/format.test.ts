import { describe, expect, it } from "vitest";
import { formatScore, normalizeScore, parseSkillList, scoreTone } from "./format";

describe("score formatting", () => {
  it("formats 0-100 scores", () => expect(formatScore(87.4)).toBe("87%"));
  it("normalizes 0-1 scores", () => expect(normalizeScore(0.82)).toBe(82));
  it("clamps out of range scores", () => {
    expect(normalizeScore(140)).toBe(100);
    expect(normalizeScore(-5)).toBe(0);
  });
  it("handles missing scores", () => {
    expect(formatScore(null)).toBe("—");
    expect(scoreTone(undefined)).toBe("none");
  });
  it("tones by band", () => {
    expect(scoreTone(90)).toBe("strong");
    expect(scoreTone(65)).toBe("good");
    expect(scoreTone(20)).toBe("low");
  });
  it("parses skill lists", () => expect(parseSkillList("Python, Django\nReact")).toEqual(["Python", "Django", "React"]));
});
