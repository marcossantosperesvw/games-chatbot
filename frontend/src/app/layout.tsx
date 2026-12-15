import "@fontsource-variable/inter";
import "@fontsource-variable/space-grotesk";
import type { Metadata } from "next";
import { BRAND_NAME } from "@/components/chat/brand";
import "./globals.css";

export const metadata: Metadata = {
  applicationName: BRAND_NAME,
  title: {
    default: `${BRAND_NAME} — Assistente de jogos`,
    template: `%s — ${BRAND_NAME}`,
  },
  description:
    "Descubra novos jogos, encontre tutoriais e tire dúvidas sobre plataformas, controles e configurações.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="pt-BR" className="h-full antialiased">
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
