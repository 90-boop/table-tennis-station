"use client";

import Image from "next/image";
import Link from "next/link";
import { useEffect, useState } from "react";

const API = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");

export default function VerifyEmailPage() {
  const [status, setStatus] = useState("Checking your link…");
  const [done, setDone] = useState(false);

  useEffect(() => {
    const token = window.location.hash.slice(1);
    window.history.replaceState(null, "", window.location.pathname);
    if (!token) { setStatus("This verification link is missing. Request a new one from sign in."); return; }
    if (!API) { setStatus("The account service is not configured. Please contact the station."); return; }
    fetch(`${API}/api/auth/verify-email`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }) })
      .then(async response => { const data = await response.json(); if (!response.ok) throw new Error(data.detail || "This link is invalid or has expired."); return data; })
      .then(data => { setStatus(data.message); setDone(true); })
      .catch(error => setStatus(error instanceof Error ? error.message : "Could not verify this email."));
  }, []);

  return <main className="account-action-page"><section className="account-action-card" aria-live="polite">
    <Image src="/logo.webp" alt="Table Tennis Station" width={76} height={76} priority />
    <p className="account-action-kicker">PLAYER ACCOUNT</p><h1>Email verification</h1><p className="account-action-status">{status}</p>
    {done && <Link className="pink-btn account-action-button" href="/">Continue to sign in</Link>}
  </section></main>;
}
