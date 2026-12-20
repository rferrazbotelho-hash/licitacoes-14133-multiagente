import type { Metadata } from "next";
import { Plus_Jakarta_Sans, IBM_Plex_Mono } from "next/font/google";
import "./globals.css";

const jakarta = Plus_Jakarta_Sans({
  variable: "--font-jakarta",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
});

const ibmMono = IBM_Plex_Mono({
  variable: "--font-ibm-mono",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
});

export const metadata: Metadata = {
  title: "LicitaFlow 14.133 — Sistema Multiagente de Automação de Licitações",
  description:
    "Esteira multiagente de IA para automação integral da fase preparatória de licitações municipais conforme a Lei nº 14.133/2021, integrada à API pública do PNCP com geração de documentos A4 (.docx) e pacote completo (.zip).",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="pt-BR" className={`${jakarta.variable} ${ibmMono.variable} h-full antialiased`}>
      <body className="min-h-full bg-[#F5F7FA] text-[#0F172A] font-sans selection:bg-[#0F233C] selection:text-white">
        {children}
      </body>
    </html>
  );
}
