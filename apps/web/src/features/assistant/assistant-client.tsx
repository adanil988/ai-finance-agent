"use client";

import { useState } from "react";
import { AlertCircle, CheckCircle2, FileText, Loader2, Sparkles } from "lucide-react";
import { formatMinorToDisplay } from "@ai-finance/shared-contracts";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

interface ClarificationQ {
  item_index: number | null;
  field: string;
  question_tr: string;
}

interface AnalysisInsight {
  id: string;
  metric_id: string;
  observation_tr: string;
  interpretation_tr: string;
}

interface RiskFlag {
  id: string;
  severity: "info" | "low" | "medium" | "high";
  title_tr: string;
  reason_tr: string;
  evidence_metric_id: string;
}

interface Recommendation {
  id: string;
  title_tr: string;
  rationale_tr: string;
  action_tr: string;
  priority: string;
  difficulty: string;
  estimated_monthly_impact_minor: number | null;
  user_decision: "pending" | "accepted" | "rejected" | "deferred";
}

interface AnalysisStateDto {
  job_id: string;
  status: string;
  currency: string;
  needs_user_clarification: boolean;
  needs_user_review: boolean;
  critic_status: string | null;
  clarifications: ClarificationQ[];
  extracted_items: Array<{
    kind: string;
    description: string;
    amount_minor: number | null;
    currency: string | null;
    is_approximate: boolean;
  }>;
  metrics: {
    total_income_minor: number;
    total_expense_minor: number;
    total_debt_payment_minor: number;
    total_saving_minor: number;
    net_cashflow_minor: number;
    categories: Array<{
      category_name: string;
      total_minor: number;
      share_of_outflow_pct: string;
    }>;
  } | null;
  insights: AnalysisInsight[];
  risks: RiskFlag[];
  recommendations: Recommendation[];
  trace: Array<{ node_name: string; status: string; latency_ms: number }>;
  report: { disclaimer: string; ai_generated_label_tr: string } | null;
  errors: Array<{ node: string; code?: string; message: string }>;
}

const SAMPLE_PROMPTS = [
  {
    label: "Aylık Bütçe Örneği",
    text: "Aylık net gelirim 52.000 TL. Aralık 2026 döneminde kiraya 15.000 TL, markete 6.500 TL, faturalara 2.800 TL, ulaşıma 1.800 TL, dışarıda yemeğe 4.200 TL, aboneliklere 850 TL, alışverişe 3.500 TL, kredi kartı borç ödemesine 4.000 TL ödedim. Hedefim 100.000 TL acil durum fonu biriktirmek.",
  },
  {
    label: "Kısa Gider Özeti",
    text: "2026-12-01 tarihinde maaşım 45.000 TL yattı. 2026-12-02 kira 16.000 TL ve 2026-12-05 market 4.200 TL harcadım.",
  },
  {
    label: "Belirsiz Veri Testi",
    text: "Bu ay dışarıda yemeğe yaklaşık 5 bin harcadım, market tutarını hatırlamıyorum.",
  },
] as const;

const WORKFLOW_STEPS = [
  "extraction",
  "categorization",
  "finance_engine",
  "analysis",
  "risk",
  "savings",
  "critic",
  "report",
] as const;

export function AssistantClient(): React.ReactElement {
  const [text, setText] = useState("");
  const [currency, setCurrency] = useState("TRY");
  const [periodStart, setPeriodStart] = useState("2026-12-01");
  const [periodEnd, setPeriodEnd] = useState("2026-12-31");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [jobState, setJobState] = useState<AnalysisStateDto | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [reportMsg, setReportMsg] = useState<string | null>(null);

  async function handleStart(): Promise<void> {
    setLoading(true);
    setError(null);
    setReportMsg(null);
    try {
      const startRes = await fetch("/api/ai/analysis", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          text,
          currency,
          period_start: periodStart || null,
          period_end: periodEnd || null,
        }),
      });
      const startData = (await startRes.json()) as {
        job_id?: string;
        state?: AnalysisStateDto | null;
        error?: { message?: string };
      };
      if (!startRes.ok || !startData.job_id) {
        setError(startData.error?.message ?? "Analiz başlatılamadı.");
        return;
      }
      if (startData.state) {
        setJobState(startData.state);
        setAnswers({});
        return;
      }
      const detailRes = await fetch(`/api/ai/analysis/${startData.job_id}`);
      const detail = (await detailRes.json()) as AnalysisStateDto;
      if (!detailRes.ok) {
        setError("Analiz sonucu alınamadı.");
        return;
      }
      setJobState(detail);
      setAnswers({});
    } catch {
      setError("Sunucu ile bağlantı kurulamadı.");
    } finally {
      setLoading(false);
    }
  }

  async function handleClarify(): Promise<void> {
    if (!jobState) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`/api/ai/analysis/${jobState.job_id}/clarifications`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ answers }),
      });
      const data = (await res.json()) as AnalysisStateDto & { error?: { message?: string } };
      if (!res.ok) {
        setError(data.error?.message ?? "Yanıtlar gönderilemedi.");
        return;
      }
      setJobState(data);
    } catch {
      setError("Sunucu ile bağlantı kurulamadı.");
    } finally {
      setLoading(false);
    }
  }

  async function handleDecision(
    recId: string,
    decision: "accepted" | "rejected" | "deferred",
  ): Promise<void> {
    if (!jobState) return;
    const res = await fetch(`/api/ai/analysis/${jobState.job_id}/recommendations/${recId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision }),
    });
    if (res.ok) {
      const updated = (await res.json()) as AnalysisStateDto;
      setJobState(updated);
    }
  }

  async function handleCreatePdf(): Promise<void> {
    if (!jobState) return;
    setReportMsg(null);
    const res = await fetch("/api/ai/reports", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        job_id: jobState.job_id,
        title_tr: "AI Finans Analiz Raporu",
        currency: jobState.currency,
      }),
    });
    const data = (await res.json()) as {
      report?: { id: string };
      error?: { message?: string };
    };
    if (!res.ok || !data.report) {
      setReportMsg(data.error?.message ?? "PDF oluşturulamadı.");
      return;
    }
    setReportMsg("PDF raporu oluşturuldu. Raporlar sekmesinden indirebilirsiniz.");
  }

  const stepStatusMap = new Map<string, string>();
  for (const entry of jobState?.trace ?? []) {
    stepStatusMap.set(entry.node_name, entry.status);
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Sparkles className="h-5 w-5 text-accent" aria-hidden="true" />
            AI Finans Asistanı
          </CardTitle>
          <CardDescription>
            Harici API anahtarı gerektirmeyen yerel çok ajanlı analiz motoruyla gelir, gider, borç
            veya tasarruf hedefinizi Türkçe yazın. Gerçek IBAN, TCKN, kart veya telefon bilgisi
            girmeyin; tespit edilen kişisel veriler otomatik maskelenir.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {SAMPLE_PROMPTS.map((sample) => (
              <Button
                key={sample.label}
                type="button"
                variant="outline"
                size="sm"
                onClick={() => setText(sample.text)}
              >
                {sample.label}
              </Button>
            ))}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="analysis-text">Finansal Özet Metniniz</Label>
            <textarea
              id="analysis-text"
              rows={5}
              maxLength={12000}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Örn: Aylık net gelirim 52.000 TL. Kiraya 15.000 TL, markete 6.500 TL harcadım..."
              className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm shadow-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div className="space-y-1">
              <Label htmlFor="analysis-currency">Para Birimi</Label>
              <select
                id="analysis-currency"
                value={currency}
                onChange={(e) => setCurrency(e.target.value)}
                className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm"
              >
                <option value="TRY">TRY</option>
                <option value="USD">USD</option>
                <option value="EUR">EUR</option>
              </select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="period-start">Dönem Başlangıç</Label>
              <Input
                id="period-start"
                type="date"
                value={periodStart}
                onChange={(e) => setPeriodStart(e.target.value)}
              />
            </div>
            <div className="space-y-1">
              <Label htmlFor="period-end">Dönem Bitiş</Label>
              <Input
                id="period-end"
                type="date"
                value={periodEnd}
                onChange={(e) => setPeriodEnd(e.target.value)}
              />
            </div>
          </div>

          {error ? (
            <div className="flex items-center gap-2 rounded-md border border-destructive/40 bg-destructive/10 p-3 text-sm text-destructive">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          ) : null}

          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-muted-foreground">
              Girdi verileri onayınız olmadan veritabanına kaydedilmez.
            </p>
            <Button type="button" onClick={() => void handleStart()} disabled={loading}>
              {loading ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
              Analizi Başlat
            </Button>
          </div>
        </CardContent>
      </Card>

      {jobState ? (
        <div className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">İş Akışı Adımları ({jobState.status})</CardTitle>
              <CardDescription>
                AI tarafından oluşturulan özet — sayısal değerler Finance Engine ile doğrulanır.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="flex flex-wrap gap-2">
                {WORKFLOW_STEPS.map((step) => {
                  const st = stepStatusMap.get(step);
                  const isOk = st === "ok" || st === "short_circuited";
                  const isFailed = st === "failed";
                  const isPaused = st === "paused";
                  const badgeClass = isOk
                    ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                    : isFailed
                      ? "border-red-300 bg-red-50 text-red-800"
                      : isPaused
                        ? "border-amber-300 bg-amber-50 text-amber-800"
                        : "border-border bg-muted text-muted-foreground";
                  return (
                    <span
                      key={step}
                      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs ${badgeClass}`}
                    >
                      {isOk ? <CheckCircle2 className="h-3 w-3" aria-hidden="true" /> : null}
                      {isFailed ? <AlertCircle className="h-3 w-3" aria-hidden="true" /> : null}
                      {step}
                    </span>
                  );
                })}
              </div>

              {jobState.errors.length > 0 ? (
                <div className="space-y-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-900">
                  {jobState.errors.map((err, idx) => (
                    <div key={`${err.node}-${idx}`}>
                      <p className="font-medium">
                        Hata ({err.node}): {err.message}
                      </p>
                      {err.code === "PROVIDER_NOT_CONFIGURED" ? (
                        <p className="mt-1 text-xs text-red-800">
                          Vercel → <strong>ai-finance-agent-api</strong> → Settings → Environment
                          Variables bölümüne <strong>GOOGLE_API_KEY</strong> ekleyip Redeploy
                          yapmanız gerekiyor.
                        </p>
                      ) : null}
                    </div>
                  ))}
                </div>
              ) : null}
            </CardContent>
          </Card>

          {jobState.status === "needs_input" && jobState.clarifications.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Netleştirme Gerekiyor</CardTitle>
                <CardDescription>
                  Analizin güvenilir tamamlanması için aşağıdaki eksik bilgileri yanıtlayın.
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-3">
                {jobState.clarifications.map((q, idx) => {
                  const key = `${q.field}_${idx}`;
                  return (
                    <div key={key} className="space-y-1">
                      <Label htmlFor={key}>{q.question_tr}</Label>
                      <Input
                        id={key}
                        value={answers[key] ?? ""}
                        onChange={(e) => setAnswers((prev) => ({ ...prev, [key]: e.target.value }))}
                        placeholder="Yanıtınızı yazın..."
                      />
                    </div>
                  );
                })}
                <Button type="button" onClick={() => void handleClarify()} disabled={loading}>
                  Yanıtları Gönder ve Devam Et
                </Button>
              </CardContent>
            </Card>
          ) : null}

          {jobState.metrics ? (
            <>
              <div className="grid gap-4 sm:grid-cols-4">
                {[
                  {
                    l: "Toplam Gelir",
                    v: formatMinorToDisplay(jobState.metrics.total_income_minor, jobState.currency),
                  },
                  {
                    l: "Toplam Gider",
                    v: formatMinorToDisplay(
                      jobState.metrics.total_expense_minor,
                      jobState.currency,
                    ),
                  },
                  {
                    l: "Borç Ödemesi",
                    v: formatMinorToDisplay(
                      jobState.metrics.total_debt_payment_minor,
                      jobState.currency,
                    ),
                  },
                  {
                    l: "Net Nakit Akışı",
                    v: formatMinorToDisplay(jobState.metrics.net_cashflow_minor, jobState.currency),
                  },
                ].map((c) => (
                  <Card key={c.l}>
                    <CardHeader className="pb-2">
                      <CardDescription>{c.l}</CardDescription>
                      <CardTitle className="text-xl tabular-nums">{c.v}</CardTitle>
                    </CardHeader>
                  </Card>
                ))}
              </div>

              <div className="grid gap-4 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Ayıklanan İşlemler</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-sm">
                    {jobState.extracted_items.length === 0 ? (
                      <p className="text-muted-foreground">Ayıklanan işlem bulunamadı.</p>
                    ) : (
                      <div className="divide-y divide-border">
                        {jobState.extracted_items.map((item, idx) => (
                          <div
                            key={`${item.description}-${idx}`}
                            className="flex items-center justify-between gap-3 py-2"
                          >
                            <div className="min-w-0">
                              <p className="truncate font-medium">{item.description}</p>
                              <p className="text-xs text-muted-foreground">
                                {item.kind}
                                {item.is_approximate ? " · yaklaşık" : ""}
                              </p>
                            </div>
                            <span className="shrink-0 font-semibold tabular-nums">
                              {item.amount_minor !== null
                                ? formatMinorToDisplay(
                                    item.amount_minor,
                                    item.currency ?? jobState.currency,
                                  )
                                : "Belirsiz"}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Kategori Dağılımı</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-sm">
                    {jobState.metrics.categories.length === 0 ? (
                      <p className="text-muted-foreground">Kategori dağılımı yok.</p>
                    ) : (
                      <div className="divide-y divide-border">
                        {jobState.metrics.categories.map((cat) => (
                          <div
                            key={cat.category_name}
                            className="flex items-center justify-between gap-3 py-2"
                          >
                            <span>{cat.category_name}</span>
                            <span className="font-semibold tabular-nums">
                              {formatMinorToDisplay(cat.total_minor, jobState.currency)} (%
                              {cat.share_of_outflow_pct})
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </CardContent>
                </Card>
              </div>

              <div className="grid gap-4 lg:grid-cols-2">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Önemli İçgörüler</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3 text-sm">
                    {jobState.insights.map((ins) => (
                      <div key={ins.id} className="rounded-md border border-border p-3">
                        <p className="font-medium">{ins.observation_tr}</p>
                        <p className="text-muted-foreground">{ins.interpretation_tr}</p>
                      </div>
                    ))}
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Risk ve Dikkat Noktaları</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3 text-sm">
                    {jobState.risks.length === 0 ? (
                      <p className="text-muted-foreground">Belirgin risk bulgusu yok.</p>
                    ) : (
                      jobState.risks.map((risk) => (
                        <div key={risk.id} className="rounded-md border border-border p-3">
                          <p className="font-medium">
                            [{risk.severity.toUpperCase()}] {risk.title_tr}
                          </p>
                          <p className="text-muted-foreground">{risk.reason_tr}</p>
                        </div>
                      ))
                    )}
                  </CardContent>
                </Card>
              </div>

              {jobState.recommendations.length > 0 ? (
                <Card>
                  <CardHeader>
                    <CardTitle className="text-base">Tasarruf Önerileri</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3">
                    {jobState.recommendations.map((rec) => (
                      <div
                        key={rec.id}
                        className="flex flex-col gap-2 rounded-md border border-border p-3 text-sm sm:flex-row sm:items-center sm:justify-between"
                      >
                        <div>
                          <p className="font-medium">{rec.title_tr}</p>
                          <p className="text-muted-foreground">{rec.action_tr}</p>
                          <p className="text-xs text-muted-foreground">
                            Durum: {rec.user_decision}
                          </p>
                        </div>
                        <div className="flex gap-2">
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void handleDecision(rec.id, "accepted")}
                          >
                            Kabul Et
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void handleDecision(rec.id, "deferred")}
                          >
                            Ertele
                          </Button>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void handleDecision(rec.id, "rejected")}
                          >
                            Reddet
                          </Button>
                        </div>
                      </div>
                    ))}
                  </CardContent>
                </Card>
              ) : null}

              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                <span>
                  {jobState.report?.disclaimer ??
                    "Bu çıktı finansal farkındalık ve eğitim amaçlıdır; profesyonel finansal danışmanlık değildir."}
                </span>
                <Button size="sm" variant="outline" onClick={() => void handleCreatePdf()}>
                  <FileText className="h-4 w-4" aria-hidden="true" />
                  PDF Rapor Oluştur
                </Button>
              </div>
              {reportMsg ? <p className="text-sm text-emerald-700">{reportMsg}</p> : null}
            </>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
