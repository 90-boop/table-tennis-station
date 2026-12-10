export default function AdminAccountPage() {
  return (
    <main className="admin-login-page">
      <section className="admin-login-card admin-account-card">
        <div className="admin-login-copy">
          <span className="admin-login-kicker">OWNER ACCOUNT</span>
          <h1>Credentials live <em>on the server.</em></h1>
          <p>Set ADMIN_EMAIL and ADMIN_PASSWORD in the backend environment to change the single owner login. Do not commit those values to source control.</p>
          <a className="admin-login-submit" href="/">Back to the station ↗</a>
        </div>
      </section>
    </main>
  );
}
