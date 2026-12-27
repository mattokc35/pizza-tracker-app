"use client";

import AppBar from "@mui/material/AppBar";
import Toolbar from "@mui/material/Toolbar";
import Container from "@mui/material/Container";
import Stack from "@mui/material/Stack";
import MuiLink from "@mui/material/Link";
import IconButton from "@mui/material/IconButton";
import Tooltip from "@mui/material/Tooltip";
import Box from "@mui/material/Box";
import DarkModeOutlinedIcon from "@mui/icons-material/DarkModeOutlined";
import LightModeOutlinedIcon from "@mui/icons-material/LightModeOutlined";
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
 * auth-aware NavAuth links. Rendered once from the root layout. */
export function AppHeader() {
  const pathname = usePathname();
  const { mode, toggleColorMode } = useColorMode();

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

          <Stack direction="row" spacing={1.5} sx={{ alignItems: "center" }}>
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
        </Toolbar>

        {/* Compact nav row for small screens, below the main toolbar. */}
        <Stack
          direction="row"
          spacing={2.5}
          sx={{
            display: { xs: "flex", sm: "none" },
            px: 2,
            pb: 1.5,
            overflowX: "auto",
          }}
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
                  fontSize: 13,
                  fontWeight: 500,
                  whiteSpace: "nowrap",
                  color: active ? "text.primary" : "text.secondary",
                }}
              >
                {item.label}
              </MuiLink>
            );
          })}
        </Stack>
      </Container>
    </AppBar>
  );
}

export const mainNavItems = NAV_ITEMS;
