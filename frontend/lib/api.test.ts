import { describe, expect, it } from "vitest";
import { formatDetail } from "./api";

describe("formatDetail", () => {
  it("formats FastAPI validation errors with their field locations", () => {
    expect(formatDetail([
      { loc: ["body", "household", "pincode"], msg: "String should match pattern" },
      { loc: ["body", "rules", 0, "value"], msg: "Field required" },
    ])).toBe(
      "body.household.pincode: String should match pattern; body.rules.0.value: Field required",
    );
  });

  it("formats structured backend errors without losing their reason code", () => {
    expect(formatDetail({ reason_code: "OUT_OF_STOCK", reason: "Paneer is unavailable." }))
      .toBe("Paneer is unavailable. (OUT_OF_STOCK)");
  });

  it("returns null for an unrecognized detail shape", () => {
    expect(formatDetail({ unexpected: true })).toBeNull();
  });
});
