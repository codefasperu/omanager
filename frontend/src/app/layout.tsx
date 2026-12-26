import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "./auth-context";
import Dashboard from "./dashboard";

export const metadata: Metadata = {
  title: "OManager",
  description: "Administración segura de infraestructura Odoo",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="es">
      <body>
        <AuthProvider>
          <Dashboard>{children}</Dashboard>
        </AuthProvider>
      </body>
    </html>
  );
}
