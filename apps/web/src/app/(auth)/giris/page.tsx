import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { LoginForm } from "@/features/auth/components";

interface LoginPageProps {
  searchParams: Promise<{ next?: string; hata?: string }>;
}

const ERROR_MESSAGES: Record<string, string> = {
  dogrulama: "Doğrulama bağlantısı geçersiz veya süresi dolmuş. Lütfen tekrar deneyin.",
  config: "Kimlik doğrulama servisi henüz yapılandırılmadı.",
  cikis: "Çıkış işlemi sırasında beklenmeyen bir hata oluştu.",
};

export default async function LoginPage({
  searchParams,
}: LoginPageProps): Promise<React.ReactElement> {
  const params = await searchParams;
  const errorNotice = params.hata ? ERROR_MESSAGES[params.hata] : undefined;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Giriş Yap</CardTitle>
        <CardDescription>
          Finans panelinize erişmek için e-posta adresiniz ve şifrenizle giriş yapın.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {errorNotice ? (
          <div
            role="alert"
            className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive"
          >
            {errorNotice}
          </div>
        ) : null}
        <LoginForm nextPath={params.next} />
      </CardContent>
    </Card>
  );
}
