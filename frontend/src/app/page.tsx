"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  createDashboard,
  deleteDashboard,
  listDashboards,
  renameDashboard,
  type Dashboard,
} from "@/lib/api";

const rtf = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
const UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["year", 31536000],
  ["month", 2592000],
  ["day", 86400],
  ["hour", 3600],
  ["minute", 60],
];

function relativeTime(iso: string): string {
  const seconds = (new Date(iso).getTime() - Date.now()) / 1000;
  for (const [unit, size] of UNITS) {
    if (Math.abs(seconds) >= size) return rtf.format(Math.round(seconds / size), unit);
  }
  return "just now";
}

const errMsg = (e: unknown) => (e instanceof Error ? e.message : String(e));

function TitleEditor({
  initial,
  onCommit,
  onCancel,
}: {
  initial: string;
  onCommit: (title: string) => void;
  onCancel: () => void;
}) {
  const [value, setValue] = useState(initial);
  const done = useRef(false);
  const finish = (commit: boolean) => {
    if (done.current) return;
    done.current = true;
    const title = value.trim();
    if (commit && title && title !== initial) onCommit(title);
    else onCancel();
  };
  return (
    <input
      autoFocus
      aria-label="Dashboard title"
      className="flex-1 rounded border border-zinc-300 px-2 py-1 text-sm dark:border-zinc-700 dark:bg-zinc-900"
      value={value}
      onChange={(e) => setValue(e.target.value)}
      onBlur={() => finish(true)}
      onKeyDown={(e) => {
        if (e.key === "Enter") finish(true);
        else if (e.key === "Escape") finish(false);
      }}
    />
  );
}

export default function Home() {
  const router = useRouter();
  const [dashboards, setDashboards] = useState<Dashboard[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    listDashboards()
      .then(setDashboards)
      .catch((e) => {
        setError(`Could not load dashboards: ${errMsg(e)}`);
        setDashboards([]);
      });
  }, []);

  const run = async (action: () => Promise<void>) => {
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(errMsg(e));
    }
  };

  const onCreate = () =>
    run(async () => {
      setCreating(true);
      try {
        const d = await createDashboard();
        router.push(`/d/${d.id}`);
      } finally {
        setCreating(false);
      }
    });

  const onRename = (id: string, title: string) => {
    setEditingId(null);
    return run(async () => {
      const updated = await renameDashboard(id, title);
      setDashboards((ds) => ds?.map((d) => (d.id === id ? updated : d)) ?? ds);
    });
  };

  const onDelete = (id: string) => {
    setConfirmingId(null);
    return run(async () => {
      await deleteDashboard(id);
      setDashboards((ds) => ds?.filter((d) => d.id !== id) ?? ds);
    });
  };

  const btn =
    "rounded px-2 py-1 text-sm text-zinc-600 hover:bg-zinc-100 dark:text-zinc-400 dark:hover:bg-zinc-800";

  return (
    <main className="mx-auto w-full max-w-2xl px-6 py-12">
      <div className="mb-8 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Dashboards</h1>
        <button
          onClick={onCreate}
          disabled={creating}
          className="rounded bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-700 disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
        >
          New dashboard
        </button>
      </div>

      {error && (
        <div role="alert" className="mb-4 rounded border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-800">
          {error}
        </div>
      )}

      {dashboards === null ? (
        <p className="text-sm text-zinc-500">Loading…</p>
      ) : dashboards.length === 0 ? (
        !error && <p className="text-sm text-zinc-500">No dashboards yet. Create one to get started.</p>
      ) : (
        <ul className="divide-y divide-zinc-200 rounded border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
          {dashboards.map((d) => (
            <li key={d.id} className="flex items-center gap-3 px-4 py-3">
              {editingId === d.id ? (
                <TitleEditor
                  initial={d.title}
                  onCommit={(t) => onRename(d.id, t)}
                  onCancel={() => setEditingId(null)}
                />
              ) : (
                <>
                  <Link href={`/d/${d.id}`} className="flex-1 font-medium hover:underline">
                    {d.title}
                  </Link>
                  <span className="text-xs text-zinc-500">{relativeTime(d.updated_at)}</span>
                  {confirmingId === d.id ? (
                    <span className="flex items-center gap-1 text-sm">
                      Delete?
                      <button className={btn} onClick={() => onDelete(d.id)}>
                        Yes
                      </button>
                      <button className={btn} onClick={() => setConfirmingId(null)}>
                        Cancel
                      </button>
                    </span>
                  ) : (
                    <>
                      <button className={btn} onClick={() => setEditingId(d.id)}>
                        Rename
                      </button>
                      <button className={btn} onClick={() => setConfirmingId(d.id)}>
                        Delete
                      </button>
                    </>
                  )}
                </>
              )}
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
