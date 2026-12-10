"use client";

import { useRef, useState } from "react";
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
    <div className="fixed bottom-4 right-4 z-50">
      {open && (
        <div className="mb-2 flex h-[32rem] w-80 flex-col rounded-lg border border-gray-200 bg-white shadow-xl">
          <div className="flex items-center justify-between border-b px-3 py-2">
            <p className="font-semibold text-sm">🍕 Pizza Concierge</p>
            <button
              aria-label="Close concierge"
              onClick={() => setOpen(false)}
              className="text-gray-400 hover:text-gray-600"
            >
              ✕
            </button>
          </div>

          <div className="flex-1 space-y-3 overflow-y-auto p-3">
            {turns.length === 0 && (
              <p className="text-xs text-gray-400">
                Ask me things like &ldquo;find me a thin-crust place near
                Hoboken with great value&rdquo; or &ldquo;what do you
                recommend for me?&rdquo;
              </p>
            )}
            {turns.map((turn, i) => (
              <div key={i} className="space-y-2">
                <div
                  className={
                    turn.role === "user"
                      ? "ml-auto max-w-[85%] rounded-lg bg-blue-600 px-3 py-1.5 text-sm text-white"
                      : "max-w-[85%] rounded-lg bg-gray-100 px-3 py-1.5 text-sm"
                  }
                >
                  {turn.text}
                </div>
                {turn.results && turn.results.length > 0 && (
                  <div className="space-y-2">
                    {turn.results.map((item) => (
                      <ConciergePizzeriaCard key={item.id} item={item} />
                    ))}
                  </div>
                )}
              </div>
            ))}
            {sending && (
              <p className="text-xs text-gray-400">Thinking…</p>
            )}
            {error && <p className="text-xs text-red-600">{error}</p>}
          </div>

          <form onSubmit={handleSend} className="flex gap-2 border-t p-2">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask the concierge..."
              className="flex-1 rounded border border-gray-300 px-2 py-1 text-sm"
              disabled={sending}
            />
            <button
              type="submit"
              disabled={sending || !input.trim()}
              className="rounded bg-blue-600 px-3 py-1 text-sm text-white disabled:opacity-50"
            >
              Send
            </button>
          </form>
        </div>
      )}

      <button
        onClick={() => setOpen((v) => !v)}
        aria-label="Toggle pizza concierge chat"
        className="flex h-12 w-12 items-center justify-center rounded-full bg-blue-600 text-xl text-white shadow-lg hover:bg-blue-700"
      >
        🍕
      </button>
    </div>
  );
}
