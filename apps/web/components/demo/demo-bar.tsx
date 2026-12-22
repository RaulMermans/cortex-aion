"use client";

import Link from "next/link";
import { useState } from "react";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import { resetDemo } from "@/lib/demo";

export function DemoBar() {
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <div role="region" aria-label="About this demonstration" className="flex flex-wrap items-center gap-x-4 gap-y-1 border-b border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5 text-xs md:px-4 print:hidden">
      <p className="min-w-0 flex-1">
        Public demonstration with synthetic data.<span className="max-sm:hidden"> Your changes are visible only to you and are deleted after 30 minutes without use.</span>
      </p>
      <Link href="/" className="min-h-6 content-center hover:underline">
        Guide
      </Link>
      <button type="button" className="min-h-6 hover:underline" onClick={() => setAsking(true)}>
        Start over
      </button>
      {asking ? (
        <Dialog label="Start over" onClose={() => setAsking(false)} className="max-w-sm">
          <div className="space-y-3 p-4 text-sm">
            <h2 className="text-base font-semibold">Start over?</h2>
            <p className="text-[var(--muted)]">Your investigations, decisions, saved views and report outline in this demonstration are deleted.</p>
            {error ? <p role="alert" className="text-[var(--warn)]">{error}</p> : null}
            <div className="flex justify-end gap-2">
              <Button onClick={() => setAsking(false)}>Keep my changes</Button>
              <Button
                variant="danger"
                onClick={() =>
                  void resetDemo()
                    .then(() => window.location.assign("/"))
                    .catch((err: unknown) => setError(err instanceof ApiError ? err.message : "The demonstration could not be reset."))
                }
              >
                Delete and start over
              </Button>
            </div>
          </div>
        </Dialog>
      ) : null}
    </div>
  );
}
