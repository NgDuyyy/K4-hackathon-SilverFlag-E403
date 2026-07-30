import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Page Tutor — Document Viewer + AI Assistant",
  description:
    "Upload a document, page through it, and ask the assistant to summarize exactly the pages you point to.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="h-full">
      <body className="h-full">{children}</body>
    </html>
  );
}
