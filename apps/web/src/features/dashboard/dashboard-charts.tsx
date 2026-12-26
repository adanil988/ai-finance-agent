"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export interface CategoryChartDatum {
  name: string;
  amount: number;
}

export interface FlowChartDatum {
  label: string;
  amount: number;
  fill: string;
}

const BAR_COLORS = ["#1e3a5f", "#2563eb", "#0f766e", "#d97706", "#7c3aed", "#64748b"];

function formatTry(value: number): string {
  return (
    new Intl.NumberFormat("tr-TR", {
      maximumFractionDigits: 0,
    }).format(value) + " TL"
  );
}

export function DashboardCharts({
  flowData,
  categoryData,
}: Readonly<{
  flowData: FlowChartDatum[];
  categoryData: CategoryChartDatum[];
}>): React.ReactElement {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle className="text-base">Gelir / Gider Dengesi</CardTitle>
          <CardDescription>Seçili para birimi (TRY) üzerinden dönem toplamları.</CardDescription>
        </CardHeader>
        <CardContent>
          {flowData.every((d) => d.amount === 0) ? (
            <p className="py-12 text-center text-sm text-muted-foreground">
              Grafik için henüz işlem kaydı bulunmuyor.
            </p>
          ) : (
            <div className="h-64 w-full" aria-label="Gelir gider karşılaştırma grafiği">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={flowData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="label" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} tickFormatter={(v: number) => `${v}`} />
                  <Tooltip formatter={(value) => formatTry(Number(value ?? 0))} />
                  <Legend />
                  <Bar dataKey="amount" name="Tutar (TRY)" radius={[6, 6, 0, 0]}>
                    {flowData.map((entry) => (
                      <Cell key={entry.label} fill={entry.fill} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Kategori Dağılımı</CardTitle>
          <CardDescription>Gider ve borç ödemelerinin kategorilere göre dağılımı.</CardDescription>
        </CardHeader>
        <CardContent>
          {categoryData.length === 0 ? (
            <p className="py-12 text-center text-sm text-muted-foreground">
              Kategori grafiği için gider kaydı ekleyin veya AI Asistan ile analiz başlatın.
            </p>
          ) : (
            <div className="h-64 w-full" aria-label="Kategori dağılım grafiği">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={categoryData} layout="vertical" margin={{ left: 24 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" tick={{ fontSize: 12 }} />
                  <YAxis type="category" dataKey="name" width={110} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(value) => formatTry(Number(value ?? 0))} />
                  <Bar dataKey="amount" name="Harcama (TRY)" radius={[0, 6, 6, 0]}>
                    {categoryData.map((entry, idx) => (
                      <Cell
                        key={entry.name}
                        fill={BAR_COLORS[idx % BAR_COLORS.length] ?? "#1e3a5f"}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
