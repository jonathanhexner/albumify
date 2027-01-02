/** The landing page (spec-122 R2): what Albumify does in three steps, the example albums (R13, from their own
 * sealed source), and the way in. Open to everyone; the "Open Albumify" button leads to sign-in when needed. */
import Link from "next/link";

import { TesterRibbon } from "@/components/TesterRibbon";
import { t, tree } from "@/lib/copy";
import { showcaseFromEnv, type ShowcaseAlbum } from "@/lib/showcase";

export const dynamic = "force-dynamic";

interface Step {
  title: string;
  body: string;
}

function Steps() {
  return (
    <section aria-labelledby="steps-title" className="landing-steps">
      <h2 id="steps-title" className="display">{t("landing.stepsTitle")}</h2>
      <ol>
        {tree<Step[]>("landing.steps").map((step, i) => (
          <li key={step.title}>
            <span className="step-num display" aria-hidden="true">{i + 1}</span>
            <h3>{step.title}</h3>
            <p>{step.body}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

function Examples({ albums, standIn }: { albums: ShowcaseAlbum[]; standIn: boolean }) {
  return (
    <section aria-labelledby="examples-title" className="landing-examples" data-testid="examples">
      <h2 id="examples-title" className="display">{t("landing.examplesTitle")}</h2>
      {albums.length === 0 ? <p className="muted">{t("landing.examplesSoon")}</p> : (
        <>
          <p className="muted">{t("landing.examplesIntro")}</p>
          {standIn ? <p className="note tester-note">{t("showcase.tester")}</p> : null}
          <ul className="cards">
            {albums.map((a) => (
              <li key={a.slug} className="card">
                <Link href={`/showcase/${a.slug}`} aria-label={t("landing.exampleOpen", { name: a.name })} style={{ display: "block", textDecoration: "none" }}>
                  <div className="cover">{a.photos.slice(0, 3).map((p) => <img key={p.photo_id} src={p.url} alt="" />)}</div>
                  <div className="body">
                    <h3 className="display">{a.name}</h3>
                    <p className="muted">{t("landing.examplePicked", { n: a.n_picks, total: a.n_photos })}</p>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

export default async function Landing() {
  const source = showcaseFromEnv();
  const albums = await source.list();
  return (
    <>
      <TesterRibbon />
      <main className="page landing" id="main">
        <section className="hero">
          <p className="eyebrow">{t("landing.eyebrow")}</p>
          <h1 className="display">{t("landing.title")}</h1>
          <p className="lede">{t("landing.lede")}</p>
          <div className="hero-actions">
            <Link className="tap solid big" href="/albums" prefetch={false}>{t("site.openApp")}</Link>
            <Link className="tap outline big" href="/how">{t("landing.how")}</Link>
          </div>
        </section>
        <Steps />
        <Examples albums={albums} standIn={source.standIn} />
        <p className="landing-privacy"><Link className="tap link" href="/privacy">{t("landing.privacy")}</Link></p>
      </main>
    </>
  );
}
