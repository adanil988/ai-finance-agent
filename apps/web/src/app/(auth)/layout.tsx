import Link from "next/link";
import { ShieldCheck } from "lucide-react";

export default function AuthLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>): React.ReactElement {
  return (
    <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-6 py-12">
      <div className="mb-8 flex flex-col items-center space-y-2 text-center">
        <Link
          href="/"
          className="inline-flex items-center gap-2 text-lg font-bold tracking-tight text-primary"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </span>
          AI Finance Agent
        </Link>
        <p className="text-xs text-muted-foreground">
          Güvenli, çok ajanlı kişisel finans farkındalık platformu
        </p>
      </div>
      {children}
      <p className="mt-8 text-center text-xs text-muted-foreground">
        Bu platform lisanslı yatırım, kredi, vergi veya hukuki danışmanlık sağlamaz.
      </p>
    </main>
  );
}
