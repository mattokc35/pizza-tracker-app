"use client";

import { useEffect, useState } from "react";
import AppBar from "@mui/material/AppBar";
import Toolbar from "@mui/material/Toolbar";
import Container from "@mui/material/Container";
import Stack from "@mui/material/Stack";
import MuiLink from "@mui/material/Link";
import IconButton from "@mui/material/IconButton";
import Tooltip from "@mui/material/Tooltip";
import Box from "@mui/material/Box";
import Drawer from "@mui/material/Drawer";
import Divider from "@mui/material/Divider";
import DarkModeOutlinedIcon from "@mui/icons-material/DarkModeOutlined";
import LightModeOutlinedIcon from "@mui/icons-material/LightModeOutlined";
import MenuIcon from "@mui/icons-material/Menu";
import NextLink from "next/link";
import { usePathname } from "next/navigation";
import { useColorMode } from "@/lib/ThemeRegistry";
import { NavAuth } from "./NavAuth";

const NAV_ITEMS = [
  { href: "/", label: "Pizzerias" },
  { href: "/map", label: "Map" },
  { href: "/pizzerias/new", label: "Add Pizzeria" },
];

/** App-wide header: wordmark, primary nav, dark mode toggle, and the
 * auth-aware NavAuth links. Rendered once from the root layout.
 *
 * Mobile-first breakpoint: below MUI's default `sm` (600px) — the point
 * at which a typical phone screen (portrait or landscape) stops being
 * able to comfortably fit the full horizontal nav + auth links — the
 * entire nav (primary links, dark mode toggle, profile/logout) collapses
 * behind a single hamburger menu that opens a side Drawer. At `sm` and
 * above, everything renders inline in the toolbar as before. This is the
 * standard MUI "responsive AppBar" pattern (see MUI's own
 * ResponsiveAppBar example) rather than letting content overflow or
 * silently get clipped off-screen.
 */
export function AppHeader() {
  const pathname = usePathname();
  const { mode, toggleColorMode } = useColorMode();
  const [drawerOpen, setDrawerOpen] = useState(false);

  // Close the drawer automatically on navigation (e.g. after tapping a
  // link) rather than relying on every link's onClick to also close it.
  useEffect(() => {
    setDrawerOpen(false);
  }, [pathname]);

  return (
    <AppBar position="sticky">
      <Container maxWidth="lg" disableGutters>
        <Toolbar sx={{ gap: 3.5, px: { xs: 2, sm: 3 } }}>
          <MuiLink
            component={NextLink}
            href="/"
            underline="none"
            sx={{
              fontWeight: 800,
              fontSize: 19,
              letterSpacing: "-0.02em",
              color: "text.primary",
              whiteSpace: "nowrap",
            }}
          >
            🍕 Pizza Tracker
          </MuiLink>

          <Stack
            direction="row"
            spacing={2.75}
            sx={{ display: { xs: "none", sm: "flex" }, flex: 1 }}
          >
            {NAV_ITEMS.map((item) => {
              const active = pathname === item.href;
              return (
                <MuiLink
                  key={item.href}
                  component={NextLink}
                  href={item.href}
                  underline="none"
                  sx={{
                    fontSize: 14,
                    fontWeight: 500,
                    color: active ? "text.primary" : "text.secondary",
                    borderBottom: 2,
                    borderColor: active ? "primary.main" : "transparent",
                    pb: "6px",
                    "&:hover": { color: "text.primary" },
                  }}
                >
                  {item.label}
                </MuiLink>
              );
            })}
          </Stack>

          <Box sx={{ display: { xs: "flex", sm: "none" }, flex: 1 }} />

          {/* Desktop/tablet (sm+): dark mode toggle + auth links inline. */}
          <Stack
            direction="row"
            spacing={1.5}
            sx={{ alignItems: "center", display: { xs: "none", sm: "flex" } }}
          >
            <Tooltip title={mode === "dark" ? "Switch to light mode" : "Switch to dark mode"}>
              <IconButton
                aria-label="Toggle dark mode"
                onClick={toggleColorMode}
                size="small"
                sx={{ color: "text.secondary" }}
              >
                {mode === "dark" ? (
                  <LightModeOutlinedIcon fontSize="small" />
                ) : (
                  <DarkModeOutlinedIcon fontSize="small" />
                )}
              </IconButton>
            </Tooltip>
            <NavAuth />
          </Stack>

          {/* Mobile (xs): single hamburger menu, everything else lives in
              the Drawer below. */}
          <IconButton
            aria-label="Open menu"
            onClick={() => setDrawerOpen(true)}
            size="small"
            sx={{ display: { xs: "flex", sm: "none" }, color: "text.secondary" }}
          >
            <MenuIcon />
          </IconButton>
        </Toolbar>
      </Container>

      <Drawer anchor="right" open={drawerOpen} onClose={() => setDrawerOpen(false)}>
        <Box
          role="presentation"
          sx={{ width: 260, py: 2.5, px: 2.5, display: "flex", flexDirection: "column", gap: 0.5 }}
        >
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            return (
              <MuiLink
                key={item.href}
                component={NextLink}
                href={item.href}
                underline="none"
                onClick={() => setDrawerOpen(false)}
                sx={{
                  fontSize: 15,
                  fontWeight: 500,
                  py: 0.75,
                  color: active ? "text.primary" : "text.secondary",
                }}
              >
                {item.label}
              </MuiLink>
            );
          })}

          <Divider sx={{ my: 1 }} />

          <Stack direction="row" spacing={1} sx={{ alignItems: "center", py: 0.5 }}>
            <IconButton
              aria-label="Toggle dark mode"
              onClick={toggleColorMode}
              size="small"
              sx={{ color: "text.secondary" }}
            >
              {mode === "dark" ? (
                <LightModeOutlinedIcon fontSize="small" />
              ) : (
                <DarkModeOutlinedIcon fontSize="small" />
              )}
            </IconButton>
            <Box component="span" sx={{ fontSize: 14, color: "text.secondary" }}>
              {mode === "dark" ? "Light mode" : "Dark mode"}
            </Box>
          </Stack>

          <Divider sx={{ my: 1 }} />

          <NavAuth variant="vertical" onNavigate={() => setDrawerOpen(false)} />
        </Box>
      </Drawer>
    </AppBar>
  );
}

export const mainNavItems = NAV_ITEMS;
