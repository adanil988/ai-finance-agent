import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin", "latin-ext"],
  variable: "--font-inter",
  display: "swap",
});

export const metadata: Metadata = {
  title: "AI Finance Agent — Çok Ajanlı Kişisel Finans Platformu",
  description:
    "Doğal dil girdilerini yapılandıran, deterministik finansal hesaplama yapan ve kişiselleştirilmiş tasarruf içgörüleri sunan güvenli çok ajanlı finansal farkındalık platformu.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>): React.ReactElement {
  return (
    <html lang="tr" className={inter.variable}>
      <body className="min-h-screen bg-background text-foreground antialiased">{children}</body>
    </html>
  );
}
