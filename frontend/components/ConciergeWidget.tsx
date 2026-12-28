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
            mb: 1.5,
            width: 320,
            height: "32rem",
            display: "flex",
            flexDirection: "column",
            borderRadius: 3,
            overflow: "hidden",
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

      <Fab
        color="primary"
        onClick={() => setOpen((v) => !v)}
        aria-label="Toggle pizza concierge chat"
        sx={{ fontSize: 22 }}
      >
        🍕
      </Fab>
    </Box>
  );
}
