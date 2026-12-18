import type { CourseNewsBrief } from "../types";

interface CourseNewsProps {
  news: CourseNewsBrief;
}

const CATEGORY_LABELS: Record<string, string> = {
  famous_player: "Notable Player",
  tournament: "Tournament",
  news: "News",
  architecture: "Architecture",
  renovation: "Renovation",
};

export function CourseNews({ news }: CourseNewsProps) {
  return (
    <article className="section-card col-12" aria-labelledby="heading-news">
      <div className="section-head">
        <h2 id="heading-news">Stories, History &amp; Notable Players</h2>
        <span className="section-sub">{news.highlights.length} cited highlights</span>
      </div>

      {(news.famous_players_noted.length > 0 || news.major_tournaments_hosted.length > 0) && (
        <dl className="kv-grid" style={{ margin: 0 }}>
          {news.famous_players_noted.length > 0 && (
            <div className="kv-item">
              <dt>Notable Players</dt>
              <dd>{news.famous_players_noted.join(" · ")}</dd>
            </div>
          )}
          {news.major_tournaments_hosted.length > 0 && (
            <div className="kv-item">
              <dt>Tournaments Hosted</dt>
              <dd>{news.major_tournaments_hosted.join(" · ")}</dd>
            </div>
          )}
        </dl>
      )}

      <div className="news-list">
        {news.highlights.length === 0 ? (
          <p className="section-sub">
            No public news articles or notable-player stories were indexed for this course.
          </p>
        ) : (
          news.highlights.map((item, idx) => (
            <div key={`${item.headline}-${idx}`} className="news-row">
              <div className="news-meta">
                <span>{CATEGORY_LABELS[item.category] ?? item.category}</span>
                <span>{item.date_or_year}</span>
              </div>
              <h3 className="news-headline">{item.headline}</h3>
              <p style={{ margin: 0, fontSize: "0.88rem", color: "var(--ink-secondary)" }}>
                {item.summary}
              </p>
              {item.source_url ? (
                <a
                  href={item.source_url}
                  target="_blank"
                  rel="noreferrer"
                  style={{ fontSize: "0.78rem" }}
                >
                  {item.source_title}
                </a>
              ) : (
                <span className="section-sub">{item.source_title}</span>
              )}
            </div>
          ))
        )}
      </div>
    </article>
  );
}
