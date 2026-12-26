"use client";

import { useEffect, useState } from "react";
import { Download, FileText } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface ReportItem {
  id: string;
  title_tr: string;
  currency: string;
  size_bytes: number;
  created_at: string;
}

export function ReportsClient(): React.ReactElement {
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function refreshReports(): Promise<void> {
    try {
      const res = await fetch("/api/ai/reports");
      if (!res.ok) {
        setError("Rapor listesi alınamadı (analiz servisinin çalıştığından emin olun).");
        return;
      }
      setReports((await res.json()) as ReportItem[]);
      setError(null);
    } catch {
      setError("Rapor servisine ulaşılamadı.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    let active = true;
    fetch("/api/ai/reports")
      .then(async (res) => {
        if (!active) return;
        if (!res.ok) {
          setError("Rapor listesi alınamadı (analiz servisinin çalıştığından emin olun).");
          return;
        }
        setReports((await res.json()) as ReportItem[]);
      })
      .catch(() => {
        if (active) setError("Rapor servisine ulaşılamadı.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleGenerate(): Promise<void> {
    setError(null);
    const res = await fetch("/api/ai/reports", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title_tr: "Genel Finans Özeti", currency: "TRY" }),
    });
    if (!res.ok) {
      setError("PDF rapor oluşturulamadı.");
      return;
    }
    await refreshReports();
  }

  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
        <div>
          <CardTitle className="flex items-center gap-2 text-lg">
            <FileText className="h-5 w-5 text-accent" aria-hidden="true" />
            PDF Raporlar
          </CardTitle>
          <CardDescription>
            Türkçe karakter destekli, deterministik sayılarla üretilen rapor geçmişiniz.
          </CardDescription>
        </div>
        <Button type="button" onClick={() => void handleGenerate()}>
          Yeni Rapor Üret
        </Button>
      </CardHeader>
      <CardContent className="space-y-3">
        {error ? <p className="text-sm text-destructive">{error}</p> : null}
        {loading ? (
          <p className="text-sm text-muted-foreground">Yükleniyor...</p>
        ) : reports.length === 0 ? (
          <p className="text-sm text-muted-foreground">Henüz oluşturulmuş PDF rapor bulunmuyor.</p>
        ) : (
          <div className="divide-y divide-border">
            {reports.map((rep) => (
              <div
                key={rep.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
              >
                <div>
                  <p className="font-medium">{rep.title_tr}</p>
                  <p className="text-xs text-muted-foreground">
                    {rep.created_at.slice(0, 10)} · {rep.currency} ·{" "}
                    {Math.max(1, Math.round(rep.size_bytes / 1024))} KB
                  </p>
                </div>
                <a
                  href={`/api/ai/reports/${rep.id}/download`}
                  className={buttonVariants({ variant: "outline", size: "sm" })}
                >
                  <Download className="h-4 w-4" aria-hidden="true" />
                  İndir (PDF)
                </a>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
