export default function PrivacyPage() {
  return (
    <main className="legal-page">
      <a href="/">← Back to Table Tennis Station</a>
      <h1>Privacy Policy</h1>
      <p><strong>Development template — replace with an organisation-approved policy before public use.</strong></p>
      <h2>Information collected</h2>
      <p>The application may store account details and player profile information such as name, email, phone, date of birth, club, district, playing category, profile photo, tournament entries, match results, and player-entered performance strengths and improvement notes.</p>
      <h2>How information is used</h2>
      <p>Information is used to manage player profiles, tournament participation, match records, calendar events and rankings. Player performance notes are visible to that player and authorised administrators. Profile photos are served only to the signed-in player who owns the photo.</p>
      <h2>AI tournament seeding</h2>
      <p>If an administrator generates fixtures, the service sends pseudonymous entrant references, ranking position and points, and a whitelisted player category to the configured AI provider to recommend seed order. Player names, contact details, photos and performance notes are not sent. Review the provider's current data-processing terms and obtain any required consent before public use.</p>
      <h2>Photography and embedded video</h2>
      <p>Table tennis photography is loaded from Unsplash. International match video and live streams are loaded from YouTube only after a visitor chooses a video. Those providers may receive technical information such as the visitor's IP address and browser details under their own privacy policies. Live broadcasts can be unavailable in some regions or outside event times.</p>
      <h2>Access and security</h2>
      <p>Access should be limited to the player concerned and authorised administrators as described above. Use secure hosting, HTTPS, private durable photo storage, backups and an approved retention process before collecting real player information.</p>
      <h2>Your choices</h2>
      <p>Publish an official contact address and a process for requesting corrections or deletion before the application is opened to players.</p>
    </main>
  );
}
