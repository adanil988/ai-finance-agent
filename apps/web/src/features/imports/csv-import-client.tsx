"use client";

import { useState } from "react";
import { Upload } from "lucide-react";
import { formatMinorToDisplay } from "@ai-finance/shared-contracts";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface PreviewRow {
  row_number: number;
  occurred_date: string | null;
  description: string;
  amount_minor: number | null;
  currency: string;
  tx_type: string;
  is_valid: boolean;
  is_duplicate: boolean;
  formula_injection_detected: boolean;
  error_message: string | null;
}

interface PreviewDto {
  preview_id: string;
  filename: string;
  total_rows: number;
  valid_count: number;
  duplicate_count: number;
  error_count: number;
  formula_warning_count: number;
  rows: PreviewRow[];
}

export function CsvImportClient(): React.ReactElement {
  const [filename, setFilename] = useState("ekstre.csv");
  const [csvText, setCsvText] = useState(
    "Tarih;Açıklama;Tutar;Para Birimi;Tür\n01.12.2026;Maaş ödemesi;52.000,00;TRY;income\n05.12.2026;Market alışverişi;-1.250,50;TRY;expense",
  );
  const [dateCol, setDateCol] = useState("Tarih");
  const [descCol, setDescCol] = useState("Açıklama");
  const [amountCol, setAmountCol] = useState("Tutar");
  const [preview, setPreview] = useState<PreviewDto | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleFileChange(file: File | null): Promise<void> {
    if (!file) return;
    if (file.size > 4 * 1024 * 1024) {
      setError("Dosya boyutu 4 MB sınırını aşamaz.");
      return;
    }
    setFilename(file.name);
    setCsvText(await file.text());
    setError(null);
  }

  async function handlePreview(): Promise<void> {
    setError(null);
    setMessage(null);
    const res = await fetch("/api/ai/imports/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        filename,
        csv_text: csvText,
        mapping: {
          date_column: dateCol,
          description_column: descCol,
          amount_column: amountCol,
          currency_column: "Para Birimi",
          type_column: "Tür",
        },
      }),
    });
    const data = (await res.json()) as PreviewDto & { error?: { message?: string } };
    if (!res.ok) {
      setError(data.error?.message ?? "Önizleme başarısız oldu.");
      return;
    }
    setPreview(data);
  }

  async function handleCommit(): Promise<void> {
    if (!preview) return;
    setError(null);
    const res = await fetch("/api/ai/imports/commit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ preview_id: preview.preview_id, confirmed: true }),
    });
    const data = (await res.json()) as {
      imported_count?: number;
      error?: { message?: string };
    };
    if (!res.ok) {
      setError(data.error?.message ?? "İçe aktarma tamamlanamadı.");
      return;
    }
    setMessage(`${data.imported_count ?? 0} geçerli kayıt onayınızla içe aktarıldı.`);
    setPreview(null);
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Upload className="h-5 w-5 text-accent" aria-hidden="true" />
            Güvenli CSV İçe Aktarma
          </CardTitle>
          <CardDescription>
            Maksimum 4 MB / 2.000 satır. Önizleme ve onayınız olmadan hiçbir kayıt yazılmaz; formül
            enjeksiyonu ve mükerrer kayıtlar otomatik işaretlenir.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-1">
            <Label htmlFor="csv-file">CSV Dosyası Seç (isteğe bağlı)</Label>
            <Input
              id="csv-file"
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => void handleFileChange(e.target.files?.[0] ?? null)}
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1">
              <Label htmlFor="col-date">Tarih Sütunu</Label>
              <Input id="col-date" value={dateCol} onChange={(e) => setDateCol(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="col-desc">Açıklama Sütunu</Label>
              <Input id="col-desc" value={descCol} onChange={(e) => setDescCol(e.target.value)} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="col-amt">Tutar Sütunu</Label>
              <Input
                id="col-amt"
                value={amountCol}
                onChange={(e) => setAmountCol(e.target.value)}
              />
            </div>
          </div>

          <div className="space-y-1">
            <Label htmlFor="csv-text">CSV İçeriği</Label>
            <textarea
              id="csv-text"
              rows={5}
              value={csvText}
              onChange={(e) => setCsvText(e.target.value)}
              className="w-full rounded-md border border-input bg-background px-3 py-2 font-mono text-xs"
            />
          </div>

          {error ? <p className="text-sm text-destructive">{error}</p> : null}
          {message ? <p className="text-sm text-emerald-700">{message}</p> : null}

          <Button type="button" onClick={() => void handlePreview()}>
            Önizleme Oluştur
          </Button>
        </CardContent>
      </Card>

      {preview ? (
        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
            <div>
              <CardTitle className="text-base">Önizleme: {preview.filename}</CardTitle>
              <CardDescription>
                Toplam {preview.total_rows} · Geçerli {preview.valid_count} · Mükerrer{" "}
                {preview.duplicate_count} · Hatalı {preview.error_count} · Formül Uyarısı{" "}
                {preview.formula_warning_count}
              </CardDescription>
            </div>
            <Button type="button" onClick={() => void handleCommit()}>
              Onayla ve İçe Aktar
            </Button>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border text-muted-foreground">
                  <th className="py-2 pr-3">Satır</th>
                  <th className="py-2 pr-3">Tarih</th>
                  <th className="py-2 pr-3">Açıklama</th>
                  <th className="py-2 pr-3">Tutar</th>
                  <th className="py-2">Durum</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {preview.rows.map((row) => (
                  <tr key={row.row_number}>
                    <td className="py-2 pr-3">{row.row_number}</td>
                    <td className="py-2 pr-3">{row.occurred_date ?? "—"}</td>
                    <td className="py-2 pr-3">{row.description}</td>
                    <td className="py-2 pr-3 tabular-nums">
                      {row.amount_minor !== null
                        ? formatMinorToDisplay(row.amount_minor, row.currency)
                        : "—"}
                    </td>
                    <td className="py-2">
                      {!row.is_valid
                        ? `Hata: ${row.error_message ?? "Geçersiz"}`
                        : row.is_duplicate
                          ? "Mükerrer (atlanacak)"
                          : row.formula_injection_detected
                            ? "Formül maskelendi"
                            : "Geçerli"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
