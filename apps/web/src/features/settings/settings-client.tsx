"use client";

import { useState } from "react";
import { Download, ShieldCheck, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function SettingsClient({ email }: Readonly<{ email: string }>): React.ReactElement {
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);

  async function handleExport(): Promise<void> {
    setStatusMsg(null);
    const res = await fetch("/api/ai/privacy/export");
    if (!res.ok) {
      setStatusMsg("Veri dışa aktarımı şu anda kullanılamıyor.");
      return;
    }
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "ai-finance-veri-disa-aktarim.json";
    link.click();
    URL.revokeObjectURL(url);
    setStatusMsg("Verileriniz JSON dosyası olarak indirildi.");
  }

  async function handleDelete(): Promise<void> {
    if (!confirmDelete) {
      setConfirmDelete(true);
      return;
    }
    const res = await fetch("/api/ai/privacy/account", { method: "DELETE" });
    if (!res.ok) {
      setStatusMsg("Hesap verileri silinemedi.");
      return;
    }
    setConfirmDelete(false);
    setStatusMsg("Arka uç verileriniz ve raporlarınız kalıcı olarak silindi.");
  }

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <ShieldCheck className="h-5 w-5 text-accent" aria-hidden="true" />
            Hesap ve Gizlilik Ayarları (KVKK)
          </CardTitle>
          <CardDescription>Aktif hesap: {email}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4 text-sm">
          <p className="text-muted-foreground">
            Geliştirme aşamasında yapay zekâ analizlerinde yalnızca sentetik veri kullanınız.
            Üretimde PII maskeleme, `store=False` ve Supabase FORCE RLS aktiftir.
          </p>
          <div className="flex flex-wrap gap-3">
            <Button type="button" variant="outline" onClick={() => void handleExport()}>
              <Download className="h-4 w-4" aria-hidden="true" />
              Verilerimi Dışa Aktar (JSON)
            </Button>
            <Button
              type="button"
              variant={confirmDelete ? "destructive" : "outline"}
              onClick={() => void handleDelete()}
            >
              <Trash2 className="h-4 w-4" aria-hidden="true" />
              {confirmDelete ? "Eminim, Tüm Verilerimi Sil" : "Hesap Verilerini Sil"}
            </Button>
          </div>
          {statusMsg ? <p className="text-sm text-primary">{statusMsg}</p> : null}
        </CardContent>
      </Card>
    </div>
  );
}
