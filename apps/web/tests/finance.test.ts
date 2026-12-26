import {
  computePercentageInt,
  formatMinorToDisplay,
  formatMinorToInput,
  parseMoneyToMinor,
  parseNonNegativeMoneyToMinor,
} from "@ai-finance/shared-contracts";
import { describe, expect, it } from "vitest";
import {
  createBudgetSchema,
  createSavingsGoalSchema,
  createTransactionSchema,
  isValidIsoDate,
} from "@/features/finance/schemas";

describe("Float-free Turkish money utilities", () => {
  it("parses Turkish and standard decimal formats to exact integer minor units", () => {
    expect(parseMoneyToMinor("1.250,50")).toBe(125_050);
    expect(parseMoneyToMinor("52.000")).toBe(5_200_000);
    expect(parseMoneyToMinor("1.250.000,50")).toBe(125_000_050);
    expect(parseMoneyToMinor("450,5")).toBe(45_050);
    expect(parseMoneyToMinor("19,99")).toBe(1_999);
    expect(parseMoneyToMinor("0,10")).toBe(10);
    expect(parseMoneyToMinor("100,29")).toBe(10_029);
    expect(parseMoneyToMinor("15000")).toBe(1_500_000);
    expect(parseMoneyToMinor("1250.75")).toBe(125_075);
    expect(parseMoneyToMinor("1,250.50")).toBe(125_050);
    expect(parseMoneyToMinor("1,250,000")).toBe(125_000_000);
  });

  it("rejects zero, negative, excess precision, and malformed strings", () => {
    expect(parseMoneyToMinor("")).toBeNull();
    expect(parseMoneyToMinor("0")).toBeNull();
    expect(parseMoneyToMinor("0,00")).toBeNull();
    expect(parseMoneyToMinor("-100")).toBeNull();
    expect(parseMoneyToMinor("12,345")).toBeNull();
    expect(parseMoneyToMinor("abc")).toBeNull();
    expect(parseMoneyToMinor("1.23,45")).toBeNull();
  });

  it("supports zero in non-negative money helper", () => {
    expect(parseNonNegativeMoneyToMinor("")).toBe(0);
    expect(parseNonNegativeMoneyToMinor("0")).toBe(0);
    expect(parseNonNegativeMoneyToMinor("0,00")).toBe(0);
    expect(parseNonNegativeMoneyToMinor("500,25")).toBe(50_025);
    expect(parseNonNegativeMoneyToMinor("-5")).toBeNull();
  });

  it("formats integer minor units without float error", () => {
    expect(formatMinorToDisplay(125_050, "TRY")).toBe("1.250,50 TL");
    expect(formatMinorToDisplay(-45_005, "TRY")).toBe("-450,05 TL");
    expect(formatMinorToDisplay(100_000, "USD")).toBe("$1.000,00");
    expect(formatMinorToInput(125_050)).toBe("1.250,50");
    expect(computePercentageInt(500_000, 2_000_000)).toBe(25);
    expect(computePercentageInt(3_000_000, 2_000_000)).toBe(100);
    expect(computePercentageInt(100, 0)).toBe(0);
  });
});

describe("FAZ 3 Finance Zod Schemas", () => {
  it("validates real calendar dates", () => {
    expect(isValidIsoDate("2026-12-31")).toBe(true);
    expect(isValidIsoDate("2026-02-29")).toBe(false);
    expect(isValidIsoDate("31-12-2026")).toBe(false);
  });

  it("validates transaction, budget, and goal payloads", () => {
    expect(
      createTransactionSchema.safeParse({
        type: "expense",
        description: "Market",
        amountMinor: "6.500,00",
        currency: "TRY",
        occurredDate: "2026-12-15",
        categoryId: "",
        isApproximate: false,
      }),
    ).toMatchObject({ success: true, data: { amountMinor: 650_000, categoryId: null } });

    expect(
      createTransactionSchema.safeParse({
        type: "expense",
        description: "Kötü para birimi",
        amountMinor: "100",
        currency: "TL",
        occurredDate: "2026-12-15",
        isApproximate: false,
      }).success,
    ).toBe(false);

    expect(
      createBudgetSchema.safeParse({
        categoryId: "",
        periodStart: "2026-12-31",
        periodEnd: "2026-12-01",
        limitMinor: "10.000",
        currency: "TRY",
      }).success,
    ).toBe(false);

    expect(
      createSavingsGoalSchema.safeParse({
        title: "Acil Durum",
        targetMinor: "20.000",
        currentMinor: "5.000",
        currency: "TRY",
        targetDate: "2027-03-31",
      }),
    ).toMatchObject({ success: true, data: { targetMinor: 2_000_000, currentMinor: 500_000 } });
  });
});
