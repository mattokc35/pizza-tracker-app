"use client";

import { useRef, useState } from "react";
import Box from "@mui/material/Box";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import Typography from "@mui/material/Typography";
import IconButton from "@mui/material/IconButton";
import TextField from "@mui/material/TextField";
import Fab from "@mui/material/Fab";
import CloseIcon from "@mui/icons-material/Close";
import SendIcon from "@mui/icons-material/Send";
import { useCurrentUser } from "@/lib/useCurrentUser";
import {
  ConciergeMessageResponse,
  ConciergeResultCard,
  sendConciergeMessage,
} from "@/lib/api";
import { ConciergePizzeriaCard } from "./ConciergePizzeriaCard";

interface ChatTurn {
  role: "user" | "assistant";
  text: string;
  results?: ConciergeResultCard[];
}

/**
 * App-wide floating AI Concierge chat widget (Phase 6 — AI Concierge).
 * Mounted once in app/layout.tsx so it's available on every page. Only
 * rendered for logged-in users, since /concierge/messages requires auth
 * (same as /recommendations).
 */
export function ConciergeWidget() {
  const { me } = useCurrentUser();
  const [open, setOpen] = useState(false);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const conversationId = useRef<string | undefined>(undefined);

  if (!me) {
    return null;
  }

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    const message = input.trim();
    if (!message || sending) return;

    setInput("");
    setError(null);
    setTurns((prev) => [...prev, { role: "user", text: message }]);
    setSending(true);
    try {
      const response: ConciergeMessageResponse = await sendConciergeMessage(
        message,
        conversationId.current
      );
      conversationId.current = response.conversation_id;
      setTurns((prev) => [
        ...prev,
        { role: "assistant", text: response.reply, results: response.results },
      ]);
    } catch (err) {
      const friendlyMessage =
        err instanceof Error && err.message.includes("(429)")
          ? "You've sent a lot of messages — try again in a bit."
          : "Something went wrong talking to the concierge. Please try again.";
      setError(friendlyMessage);
    } finally {
      setSending(false);
    }
  }

  return (
    <Box sx={{ position: "fixed", bottom: 16, right: 16, zIndex: (t) => t.zIndex.tooltip }}>
      {open && (
        <Paper
          elevation={8}
          sx={{
            // Below `sm` (600px) — the same mobile breakpoint used by
            // AppHeader — a 320px-wide floating card either overflows the
            // viewport or leaves awkward slivers of page around it, and a
            // fixed 32rem height can get clipped on short phone screens.
            // Standard mobile chat-widget UX (same pattern MUI's own
            // fullScreen Dialog recipe uses) is to go full-screen instead
            // of staying a small floating card.
            position: { xs: "fixed", sm: "static" },
            inset: { xs: 0, sm: "auto" },
            mb: { xs: 0, sm: 1.5 },
            width: { xs: "100%", sm: 320 },
            height: { xs: "100%", sm: "32rem" },
            display: "flex",
            flexDirection: "column",
            borderRadius: { xs: 0, sm: 3 },
            overflow: "hidden",
            zIndex: (t) => t.zIndex.modal,
          }}
        >
          <Stack
            direction="row"
            sx={{
              alignItems: "center",
              justifyContent: "space-between",
              px: 1.5,
              py: 1,
              borderBottom: "1px solid",
              borderColor: "divider",
            }}
          >
            <Typography variant="subtitle2" sx={{ fontWeight: 700 }}>
              🍕 Pizza Concierge
            </Typography>
            <IconButton
              aria-label="Close concierge"
              size="small"
              onClick={() => setOpen(false)}
            >
              <CloseIcon fontSize="small" />
            </IconButton>
          </Stack>

          <Stack spacing={1.5} sx={{ flex: 1, overflowY: "auto", p: 1.5 }}>
            {turns.length === 0 && (
              <Typography variant="caption" color="text.secondary">
                Ask me things like &ldquo;find me a thin-crust place near
                Hoboken with great value&rdquo; or &ldquo;what do you
                recommend for me?&rdquo;
              </Typography>
            )}
            {turns.map((turn, i) => (
              <Stack key={i} spacing={1}>
                <Box
                  sx={{
                    maxWidth: "85%",
                    ml: turn.role === "user" ? "auto" : 0,
                    borderRadius: 2,
                    px: 1.5,
                    py: 0.75,
                    fontSize: 14,
                    bgcolor: turn.role === "user" ? "primary.main" : "action.hover",
                    color: turn.role === "user" ? "primary.contrastText" : "text.primary",
                  }}
                >
                  {turn.text}
                </Box>
                {turn.results && turn.results.length > 0 && (
                  <Stack spacing={1}>
                    {turn.results.map((item) => (
                      <ConciergePizzeriaCard key={item.id} item={item} />
                    ))}
                  </Stack>
                )}
              </Stack>
            ))}
            {sending && (
              <Typography variant="caption" color="text.secondary">
                Thinking…
              </Typography>
            )}
            {error && (
              <Typography variant="caption" color="error">
                {error}
              </Typography>
            )}
          </Stack>

          <Stack
            component="form"
            onSubmit={handleSend}
            direction="row"
            spacing={1}
            sx={{ p: 1, borderTop: "1px solid", borderColor: "divider" }}
          >
            <TextField
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask the concierge..."
              disabled={sending}
              size="small"
              fullWidth
            />
            <IconButton
              type="submit"
              color="primary"
              disabled={sending || !input.trim()}
              aria-label="Send"
            >
              <SendIcon fontSize="small" />
            </IconButton>
          </Stack>
        </Paper>
      )}

      {/* On mobile the open chat panel is full-screen and already has its
          own close (X) button, so hide the FAB underneath it rather than
          let it float awkwardly over full-screen content. */}
      <Fab
        color="primary"
        onClick={() => setOpen((v) => !v)}
        aria-label="Toggle pizza concierge chat"
        sx={{ fontSize: 22, display: open ? { xs: "none", sm: "inline-flex" } : "inline-flex" }}
      >
        🍕
      </Fab>
    </Box>
  );
}
