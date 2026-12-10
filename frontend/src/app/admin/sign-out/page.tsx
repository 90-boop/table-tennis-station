"use client";

import { useEffect } from "react";

export default function AdminSignOutPage() {
  useEffect(() => {
    localStorage.removeItem("tts_token");
    localStorage.removeItem("tts_user");
    sessionStorage.removeItem("tts_token");
    sessionStorage.removeItem("tts_user");
    window.location.replace("/");
  }, []);
  return <main className="admin-login-page"><section className="admin-login-card admin-account-card"><div className="admin-login-copy"><span className="admin-login-kicker">SESSION</span><h1>Signing <em>out…</em></h1><p>Ending this device’s station session.</p></div></section></main>;
}
