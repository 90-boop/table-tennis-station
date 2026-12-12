import Link from "next/link";

const credits = [
  {
    file: "club-match.webp",
    title: "Two men playing ping-pong inside room",
    author: "Ilya Pavlov",
    source: "https://unsplash.com/photos/two-men-playing-ping-pong-inside-room-dybZ3jXtYUo",
    license: "https://unsplash.com/license",
    licenseName: "Unsplash License",
  },
  {
    file: "serve-player.webp",
    title: "Table tennis player serving front of table",
    author: "Marcus Clark",
    source: "https://unsplash.com/photos/table-tennis-player-serving-front-of-table-FMMEpT61n0c",
    license: "https://unsplash.com/license",
    licenseName: "Unsplash License",
  },
  {
    file: "training-hanoi.webp",
    title: "Table tennis player in action in Hanoi",
    author: "Anh Lee",
    source: "https://www.pexels.com/photo/table-tennis-player-in-action-in-hanoi-29439338/",
    license: "https://www.pexels.com/license/",
    licenseName: "Pexels License",
  },
  {
    file: "racket-ball.webp",
    title: "Two ping-pong paddles resting on a ping-pong table",
    author: "Mattias Banguese",
    source: "https://unsplash.com/photos/two-ping-pong-paddles-resting-on-a-ping-pong-table-TQV-46JXR_o",
    license: "https://unsplash.com/license",
    licenseName: "Unsplash License",
  },
];

export default function ImageCreditsPage() {
  return <main className="image-credits-page">
    <Link href="/" className="credits-back">← Table Tennis Station</Link>
    <p className="kicker">PHOTOGRAPHY</p>
    <h1>Image credits</h1>
    <p className="image-credits-intro">These licensed stock photographs add a little of the club atmosphere to the app. They are illustrative and do not depict registered players or station members. Images are resized, compressed and displayed with a low contrast overlay.</p>
    <div className="image-credit-list">{credits.map(credit => <article className="image-credit" key={credit.file}>
      <div><h2>{credit.title}</h2><p>Photo by {credit.author} · {credit.file}</p></div>
      <p><a href={credit.source} target="_blank" rel="noreferrer">Original photo</a><span> · </span><a href={credit.license} target="_blank" rel="noreferrer">{credit.licenseName}</a></p>
    </article>)}</div>
  </main>;
}
