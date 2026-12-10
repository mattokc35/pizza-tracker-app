import type { Metadata } from "next";
import { Auth0Provider } from "@auth0/nextjs-auth0/client";
import { NavAuth } from "@/components/NavAuth";
import { ConciergeWidget } from "@/components/ConciergeWidget";
import "./globals.css";

export const metadata: Metadata = {
  title: "Pizza Tracker",
  description: "Track and rate pizza slices across pizzerias",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="antialiased bg-gray-50 text-gray-900">
        <Auth0Provider>
          <header className="border-b bg-white">
            <nav className="max-w-3xl mx-auto px-4 py-3 flex items-center gap-4">
              <a href="/" className="font-semibold text-lg">
                🍕 Pizza Tracker
              </a>
              <a href="/pizzerias/new" className="text-sm text-blue-600 hover:underline">
                Add Pizzeria
              </a>
              <a href="/map" className="text-sm text-blue-600 hover:underline">
                Map
              </a>
              <NavAuth />
            </nav>
          </header>
          <main className="max-w-3xl mx-auto px-4 py-6">{children}</main>
          <ConciergeWidget />
        </Auth0Provider>
      </body>
    </html>
  );
}
