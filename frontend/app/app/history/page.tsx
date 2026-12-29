"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Clock, History as HistoryIcon, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import type { Conversation } from "@/lib/types";
import { EmptyState } from "@/components/ui/Primitives";

export default function HistoryPage() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .conversations()
      .then((r) => setConversations(r.conversations))
      .catch(() => undefined)
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <p className="label">Analysis History</p>
        <h1 className="mt-1 font-display text-3xl font-bold tracking-tight text-slate-100">Every run, with its trace</h1>
        <p className="mt-1 text-sm text-slate-400">Open a conversation to replay the workflow, charts and findings.</p>
      </div>

      {loading ? (
        <div className="space-y-3">
          {[0, 1, 2].map((i) => (
            <div key={i} className="glass h-20 skeleton" />
          ))}
        </div>
      ) : conversations.length ? (
        <div className="space-y-3">
          {conversations.map((c) => (
            <Link key={c.id} href={`/app/analyst?conversation=${c.id}`} className="glass card-hover flex items-center gap-4 p-4">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-indigo-400/25 bg-indigo-500/10">
                <HistoryIcon className="h-4 w-4 text-indigo-300" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-slate-200">{c.title}</p>
                <p className="mt-0.5 flex items-center gap-2 text-[11px] text-slate-500">
                  <Clock className="h-3 w-3" /> {new Date(c.created_at).toLocaleString()} · {c.message_count} messages
                </p>
              </div>
              <Sparkles className="h-4 w-4 text-slate-600" />
            </Link>
          ))}
        </div>
      ) : (
        <EmptyState
          icon={<HistoryIcon className="h-5 w-5" />}
          title="No analyses yet"
          body="Ask the analyst a question and the run will appear here with its full trace."
          action={
            <Link href="/app/analyst" className="btn-primary mt-2">
              <Sparkles className="h-4 w-4" /> Start an analysis
            </Link>
          }
        />
      )}
    </div>
  );
}
