"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

const isProduction = process.env.NODE_ENV === "production";
const API = isProduction ? "" : (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

export default function AdminSignInClient() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!API && !isProduction) {
      setError("The station API address is not configured.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const credentials = JSON.stringify({ email, password });
      let response = await fetch(`${API}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: credentials,
        cache: "no-store",
      });
      // The current Render deployment authenticates database-backed admins
      // through this route. Newer APIs return 403 for admin accounts here and
      // use the dedicated environment-admin route instead.
      if (response.status === 403 || response.status === 404) {
        response = await fetch(`${API}/api/auth/admin/login`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: credentials,
          cache: "no-store",
        });
      }
      const payload = await response.json();
      if (!response.ok) throw new Error(typeof payload.detail === "string" ? payload.detail : "Administrator sign-in failed.");
      if (payload.user?.role !== "admin" || typeof payload.access_token !== "string") {
        throw new Error("The station API returned an invalid administrator session.");
      }
      const active = remember ? localStorage : sessionStorage;
      const inactive = remember ? sessionStorage : localStorage;
      active.setItem("tts_token", payload.access_token);
      active.setItem("tts_user", JSON.stringify(payload.user));
      inactive.removeItem("tts_token");
      inactive.removeItem("tts_user");
      router.replace("/");
      router.refresh();
    } catch (signInError) {
      setError(signInError instanceof Error ? signInError.message : "Administrator sign-in failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="admin-login-page">
      <a className="admin-login-back" href="/">← Back to the station</a>
      <section className="admin-login-card">
        <div className="admin-login-art" aria-hidden="true">
          <span className="admin-orbit orbit-one" />
          <span className="admin-orbit orbit-two" />
          <span className="admin-login-ball">T</span>
          <span className="admin-stamp">OWNER<br />ACCESS</span>
        </div>
        <div className="admin-login-copy">
          <span className="admin-login-kicker">TABLE TENNIS STATION · PRIVATE AREA</span>
          <h1>Run the <em>whole show.</em></h1>
          <p>Sign in with the owner email and password configured for your station.</p>
          <form className="admin-login-form" onSubmit={signIn}>
            <label className="field">Owner email
              <input type="email" autoComplete="username" autoCapitalize="none" required maxLength={255} value={email} onChange={event => setEmail(event.target.value)} placeholder="you@example.com" />
            </label>
            <label className="field">Password
              <input type="password" autoComplete="current-password" required minLength={12} maxLength={128} value={password} onChange={event => setPassword(event.target.value)} placeholder="Your private password" />
            </label>
            <label className="admin-remember"><input type="checkbox" checked={remember} onChange={event => setRemember(event.target.checked)} /> Keep me signed in on this device</label>
            {error && <p className="admin-login-error" role="alert">{error}</p>}
            <button className="admin-login-submit" type="submit" disabled={busy}>{busy ? "Checking credentials…" : "Open admin station ↗"}</button>
          </form>
          <span className="admin-login-note">One owner account. Credentials stay on the server.</span>
        </div>
      </section>
    </main>
  );
}
