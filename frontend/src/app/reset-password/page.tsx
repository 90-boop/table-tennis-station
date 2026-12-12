"use client";

import Image from "next/image";
import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";

const API = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");

export default function ResetPasswordPage() {
  const [token, setToken] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);

  useEffect(() => {
    setToken(window.location.hash.slice(1));
    window.history.replaceState(null, "", window.location.pathname);
  }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (password !== confirm) { setMessage("Those passwords do not match."); return; }
    if (!token) { setMessage("This reset link is missing or expired. Request a new one from sign in."); return; }
    if (!API) { setMessage("The account service is not configured. Please contact the station."); return; }
    setBusy(true); setMessage("");
    try {
      const response = await fetch(`${API}/api/auth/password/reset`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token, new_password: password }) });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not reset the password.");
      setDone(true); setToken(""); setPassword(""); setConfirm(""); setMessage(data.message);
    } catch (error) { setMessage(error instanceof Error ? error.message : "Could not reset the password."); }
    finally { setBusy(false); }
  }

  return <main className="account-action-page"><section className="account-action-card">
    <Image src="/logo.webp" alt="Table Tennis Station" width={76} height={76} priority />
    <p className="account-action-kicker">PLAYER ACCOUNT</p><h1>Choose a new password</h1>
    {done ? <><p className="account-action-status" role="status">{message}</p><Link className="pink-btn account-action-button" href="/">Return to sign in</Link></> : <form className="account-action-form" onSubmit={submit}>
      <label>New password<input type="password" required minLength={12} maxLength={128} autoComplete="new-password" value={password} onChange={event => setPassword(event.target.value)} /></label>
      <label>Confirm new password<input type="password" required minLength={12} maxLength={128} autoComplete="new-password" value={confirm} onChange={event => setConfirm(event.target.value)} /></label>
      {message && <p className="account-action-status" role="alert">{message}</p>}
      <button className="pink-btn account-action-button" disabled={busy}>{busy ? "Updating…" : "Update password"}</button>
    </form>}
    <Link className="account-action-back" href="/">Back to Table Tennis Station</Link>
  </section></main>;
}
