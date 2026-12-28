import type { Metadata } from "next";
import { Inter } from "next/font/google";
import { Auth0Provider } from "@auth0/nextjs-auth0/client";
import Container from "@mui/material/Container";
import Box from "@mui/material/Box";
import { ThemeRegistry } from "@/lib/ThemeRegistry";
import { AppHeader } from "@/components/AppHeader";
import { ConciergeWidget } from "@/components/ConciergeWidget";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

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
    <html lang="en" className={inter.variable}>
      <body className="antialiased">
        <ThemeRegistry>
          <Auth0Provider>
            <AppHeader />
            <Box component="main" sx={{ minHeight: "calc(100vh - 64px)" }}>
              <Container maxWidth="lg" sx={{ py: { xs: 3, sm: 4 } }}>
                {children}
              </Container>
            </Box>
            <ConciergeWidget />
          </Auth0Provider>
        </ThemeRegistry>
      </body>
    </html>
  );
}
