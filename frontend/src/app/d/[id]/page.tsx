"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { ApiError, getDashboard, listWidgets, renameDashboard, type Dashboard, type Widget } from "@/lib/api";
import { DashboardChat } from "@/components/DashboardChat";
import { EditableTitle } from "@/components/EditableTitle";
import { WidgetGrid } from "@/components/WidgetGrid";

const backLink = (
  <Link href="/" className="text-sm text-zinc-600 hover:underline dark:text-zinc-400">
    ← Dashboards
  </Link>
);

export default function DashboardPage() {
  const { id } = useParams<{ id: string }>();
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [widgets, setWidgets] = useState<Widget[]>([]);

  useEffect(() => {
    getDashboard(id)
      .then(setDashboard)
      .catch((e) => {
        if (e instanceof ApiError && e.status === 404) setNotFound(true);
        else setError(e instanceof Error ? e.message : String(e));
      });
  }, [id]);

  const refetchWidgets = useCallback(() => {
    listWidgets(id)
      .then(setWidgets)
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, [id]);

  useEffect(refetchWidgets, [refetchWidgets]);

  const onRename = async (title: string) => {
    setEditing(false);
    try {
      setDashboard(await renameDashboard(id, title));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  if (notFound) {
    return (
      <main className="mx-auto w-full max-w-2xl px-6 py-12">
        <p className="mb-4 text-lg font-medium">Dashboard not found</p>
        {backLink}
      </main>
    );
  }

  return (
    <div className="flex h-screen flex-col">
      <header className="flex items-center gap-4 border-b border-zinc-200 px-6 py-3 dark:border-zinc-800">
        {backLink}
        {editing && dashboard ? (
          <EditableTitle initial={dashboard.title} onCommit={onRename} onCancel={() => setEditing(false)} />
        ) : (
          <h1
            className="cursor-text text-lg font-semibold"
            title="Click to rename"
            onClick={() => dashboard && setEditing(true)}
          >
            {dashboard?.title ?? "…"}
          </h1>
        )}
        {error && (
          <span role="alert" className="text-sm text-red-700">
            {error}
          </span>
        )}
      </header>
      <div className="flex min-h-0 flex-1">
        <div className="flex-1 overflow-auto p-6">
          <WidgetGrid widgets={widgets} />
        </div>
        <aside className="h-full w-[420px] shrink-0 border-l border-zinc-200 dark:border-zinc-800">
          <DashboardChat key={id} dashboardId={id} onWidgetsChanged={refetchWidgets} />
        </aside>
      </div>
    </div>
  );
}
