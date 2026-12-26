/**
 * Float kullanmayan (tam sayı minor unit / kuruş tabanlı) Türkçe para ayrıştırma ve biçimlendirme yardımcıları.
 * Hiçbir yerde parseFloat() veya ondalık çarpma kullanılmaz.
 */

export const MAX_SAFE_MINOR = 999_999_999_999;

const THOUSANDS_DOT_RE = /^\d{1,3}(\.\d{3})+$/;
const THOUSANDS_COMMA_RE = /^\d{1,3}(,\d{3})+$/;
const DIGITS_ONLY_RE = /^\d+$/;

function parseMinorParts(intPart: string, fracPart: string): number | null {
  if (!DIGITS_ONLY_RE.test(intPart) || (fracPart.length > 0 && !DIGITS_ONLY_RE.test(fracPart))) {
    return null;
  }
  if (fracPart.length > 2) {
    return null;
  }

  const paddedFrac = fracPart.padEnd(2, "0");
  const major = Number.parseInt(intPart, 10);
  const minor = Number.parseInt(paddedFrac, 10);
  if (!Number.isSafeInteger(major) || !Number.isSafeInteger(minor)) {
    return null;
  }

  const total = major * 100 + minor;
  if (!Number.isSafeInteger(total) || total <= 0 || total > MAX_SAFE_MINOR) {
    return null;
  }
  return total;
}

/**
 * Türkçe ve standart noktalı para metinlerini kuruş (integer minor unit) değerine çevirir.
 * Desteklenen örnekler: "1.250,50", "52.000", "450,5", "15000", "1250.75", "1,250.50".
 * Negatif, sıfır, 2 basamaktan fazla ondalıklı veya geçersiz metinler için null döndürür.
 */
export function parseMoneyToMinor(raw: string): number | null {
  const cleaned = raw.trim().replaceAll(/\s+/g, "");
  if (!cleaned || cleaned.startsWith("-") || cleaned.startsWith("+")) {
    return null;
  }

  const hasComma = cleaned.includes(",");
  const hasDot = cleaned.includes(".");

  if (hasComma && hasDot) {
    const lastComma = cleaned.lastIndexOf(",");
    const lastDot = cleaned.lastIndexOf(".");
    if (lastComma > lastDot) {
      // Türkçe format: 1.250.000,50
      const intRaw = cleaned.slice(0, lastComma);
      const fracRaw = cleaned.slice(lastComma + 1);
      if (cleaned.indexOf(",") !== lastComma || !THOUSANDS_DOT_RE.test(intRaw)) {
        return null;
      }
      return parseMinorParts(intRaw.replaceAll(".", ""), fracRaw);
    }
    // US format: 1,250,000.50
    const intRaw = cleaned.slice(0, lastDot);
    const fracRaw = cleaned.slice(lastDot + 1);
    if (cleaned.indexOf(".") !== lastDot || !THOUSANDS_COMMA_RE.test(intRaw)) {
      return null;
    }
    return parseMinorParts(intRaw.replaceAll(",", ""), fracRaw);
  }

  if (hasComma) {
    const parts = cleaned.split(",");
    if (parts.length !== 2) {
      // Binlik virgül grubu olabilir: 1,250,000
      if (THOUSANDS_COMMA_RE.test(cleaned)) {
        return parseMinorParts(cleaned.replaceAll(",", ""), "");
      }
      return null;
    }
    const [intRaw = "", fracRaw = ""] = parts;
    return parseMinorParts(intRaw, fracRaw);
  }

  if (hasDot) {
    if (THOUSANDS_DOT_RE.test(cleaned)) {
      // Türkçe binlik ayraç: 52.000 veya 1.250.000
      return parseMinorParts(cleaned.replaceAll(".", ""), "");
    }
    const parts = cleaned.split(".");
    if (parts.length !== 2) {
      return null;
    }
    const [intRaw = "", fracRaw = ""] = parts;
    return parseMinorParts(intRaw, fracRaw);
  }

  return parseMinorParts(cleaned, "");
}

/**
 * Sıfır veya pozitif kuruş değerlerini (ör. 0, 50000) parse eder.
 * Tasarruf hedefindeki mevcut birikim gibi 0'ın geçerli olduğu alanlar içindir.
 */
export function parseNonNegativeMoneyToMinor(raw: string): number | null {
  const cleaned = raw.trim().replaceAll(/\s+/g, "");
  if (cleaned === "" || cleaned === "0" || cleaned === "0,00" || cleaned === "0.00") {
    return 0;
  }
  return parseMoneyToMinor(cleaned);
}

function addTurkishThousands(intStr: string): string {
  return intStr.replaceAll(/\B(?=(\d{3})+(?!\d))/g, ".");
}

const CURRENCY_SYMBOLS: Record<string, string> = {
  TRY: "₺",
  USD: "$",
  EUR: "€",
};

/**
 * Minor unit tam sayı değerini float kullanmadan kullanıcıya gösterilecek metne çevirir.
 */
export function formatMinorToDisplay(amountMinor: number, currency: string): string {
  const safeMinor = Math.trunc(amountMinor);
  const isNegative = safeMinor < 0;
  const abs = Math.abs(safeMinor);
  const majorStr = addTurkishThousands(String(Math.trunc(abs / 100)));
  const fracStr = String(abs % 100).padStart(2, "0");
  const symbol = CURRENCY_SYMBOLS[currency] ?? currency;
  const sign = isNegative ? "-" : "";
  return currency === "TRY"
    ? `${sign}${majorStr},${fracStr} TL`
    : `${sign}${symbol}${majorStr},${fracStr}`;
}

/**
 * Minor unit tam sayı değerini Türkçe form input metnine çevirir (ör. 125050 -> "1.250,50").
 */
export function formatMinorToInput(amountMinor: number): string {
  const abs = Math.abs(Math.trunc(amountMinor));
  const majorStr = addTurkishThousands(String(Math.trunc(abs / 100)));
  const fracStr = String(abs % 100).padStart(2, "0");
  return `${majorStr},${fracStr}`;
}

/**
 * Hedef ilerleme yüzdesini tam sayı olarak hesaplar (0..100).
 */
export function computePercentageInt(currentMinor: number, targetMinor: number): number {
  if (targetMinor <= 0 || currentMinor <= 0) {
    return 0;
  }
  const pct = Math.trunc((currentMinor * 100) / targetMinor);
  return pct > 100 ? 100 : pct;
}
