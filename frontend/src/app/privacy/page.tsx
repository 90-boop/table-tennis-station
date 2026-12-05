export default function PrivacyPage() {
  return (
    <main style={{maxWidth: 850, margin: "48px auto", padding: 24, lineHeight: 1.7}}>
      <a href="/">← Back to Table Tennis Station</a>
      <h1>Privacy Policy</h1>
      <p><strong>Development template — replace with an organisation-approved policy before public use.</strong></p>
      <h2>Information collected</h2>
      <p>The application may store account details and player profile information such as name, email, phone, date of birth, club, district, playing category, profile photo, tournament entries, match results, and player-entered performance strengths and improvement notes.</p>
      <h2>How information is used</h2>
      <p>Information is used to manage player profiles, tournament participation, match records, calendar events and rankings. Player performance notes are visible to that player and authorised administrators. Profile photos are served only to the signed-in player who owns the photo.</p>
      <h2>AI tournament seeding</h2>
      <p>If an administrator generates fixtures, the service sends pseudonymous entrant references, ranking position and points, and a whitelisted player category to the configured AI provider to recommend seed order. Player names, contact details, photos and performance notes are not sent. Review the provider's current data-processing terms and obtain any required consent before public use.</p>
      <h2>Access and security</h2>
      <p>Access should be limited to the player concerned and authorised administrators as described above. Use secure hosting, HTTPS, private durable photo storage, backups and an approved retention process before collecting real player information.</p>
      <h2>Your choices</h2>
      <p>Publish an official contact address and a process for requesting corrections or deletion before the application is opened to players.</p>
    </main>
  );
}
