import { readGojoArt } from "./gojoArtStorage";
import "./GojoOverlay.css";

export function GojoOverlay(): JSX.Element {
  const art = readGojoArt();

  if (art) {
    return (
      <div className="gojo-overlay gojo-overlay--custom" aria-hidden="true">
        <img className="gojo-overlay__custom-art" src={art} alt="" />
        <p className="gojo-overlay__caption gojo-overlay__caption--bold">nah I&apos;d win</p>
      </div>
    );
  }

  return (
    <div className="gojo-overlay" aria-hidden="true">
      <div className="gojo-overlay__hair-wrap">
        <div className="gojo-overlay__hair-outline" />
        <div className="gojo-overlay__hair" />
      </div>
      <div className="gojo-overlay__eyes">
        <div className="gojo-overlay__eye">
          <div className="gojo-overlay__eye-outline" />
          <div className="gojo-overlay__sclera" />
          <div className="gojo-overlay__iris">
            <div className="gojo-overlay__pupil" />
            <div className="gojo-overlay__glint" />
          </div>
        </div>
        <div className="gojo-overlay__eye">
          <div className="gojo-overlay__eye-outline" />
          <div className="gojo-overlay__sclera" />
          <div className="gojo-overlay__iris">
            <div className="gojo-overlay__pupil" />
            <div className="gojo-overlay__glint" />
          </div>
        </div>
      </div>
      <p className="gojo-overlay__caption">nah I&apos;d win</p>
    </div>
  );
}
