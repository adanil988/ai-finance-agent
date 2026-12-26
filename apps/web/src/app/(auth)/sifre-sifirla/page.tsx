import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ResetPasswordForm } from "@/features/auth/components";

export default function ResetPasswordPage(): React.ReactElement {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Şifre Sıfırlama</CardTitle>
        <CardDescription>
          E-posta adresinizi girin; kayıtlıysa size şifre yenileme bağlantısı gönderelim.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <ResetPasswordForm />
      </CardContent>
    </Card>
  );
}
