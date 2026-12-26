/**
 * Güvenli yönlendirme (open redirect) koruması.
 * Yalnızca tek "/" ile başlayan göreli uygulama içi yollara izin verir.
 */
export function sanitizeNextPath(next: string | null | undefined, fallback = "/dashboard"): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.includes("\\")) {
    return fallback;
  }
  return next;
}
