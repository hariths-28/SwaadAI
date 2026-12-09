"use client";

// Today screen (PRD Section 14). Owner: Person 4.
// For now it only shows whether the backend is reachable.
import { useEffect, useState } from "react";
import { api, API_URL } from "@/lib/api";

export default function TodayPage() {
  const [status, setStatus] = useState("checking…");

  useEffect(() => {
    api
      .health()
      .then(() => setStatus("connected"))
      .catch(() => setStatus("not reachable — is uvicorn running?"));
  }, []);

  return (
    <div className="space-y-2">
      <h1 className="text-2xl font-semibold">आज · Today</h1>
      <p>
        Backend ({API_URL}): <strong>{status}</strong>
      </p>
      <p className="text-muted-foreground">TODO (Person 4): call status, chosen menu, order, escalation, budget.</p>
    </div>
  );
}
