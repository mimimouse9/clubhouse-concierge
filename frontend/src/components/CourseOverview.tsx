import type { CourseProfile } from "../types";

interface CourseOverviewProps {
  course: CourseProfile;
}

export function CourseOverview({ course }: CourseOverviewProps) {
  return (
    <article className="section-card col-7" aria-labelledby="heading-course">
      <div className="section-head">
        <h2 id="heading-course">Course &amp; Facilities</h2>
        <span className="section-sub">{course.course_style}</span>
      </div>

      <p style={{ margin: 0, color: "var(--ink-secondary)" }}>{course.summary}</p>

      <div className="stat-strip">
        <div className="stat-cell">
          <div className="stat-label">Holes</div>
          <div className="stat-value mono">{course.holes ?? "—"}</div>
        </div>
        <div className="stat-cell">
          <div className="stat-label">Par</div>
          <div className="stat-value mono">{course.par ?? "—"}</div>
        </div>
        <div className="stat-cell">
          <div className="stat-label">Slope</div>
          <div className="stat-value mono" style={{ fontSize: "1.15rem" }}>
            {course.slope_rating}
          </div>
        </div>
        <div className="stat-cell">
          <div className="stat-label">Rating</div>
          <div className="stat-value mono" style={{ fontSize: "1.15rem" }}>
            {course.course_rating}
          </div>
        </div>
      </div>

      <dl className="kv-grid" style={{ margin: 0 }}>
        <div className="kv-item">
          <dt>Difficulty</dt>
          <dd>{course.difficulty_level}</dd>
        </div>
        <div className="kv-item">
          <dt>Expected Round Time</dt>
          <dd>{course.expected_round_duration}</dd>
        </div>
        <div className="kv-item">
          <dt>Length</dt>
          <dd>{course.yardage_or_length}</dd>
        </div>
        <div className="kv-item">
          <dt>Dress Code</dt>
          <dd>{course.dress_code}</dd>
        </div>
      </dl>

      {course.walking_or_cart_notes && course.walking_or_cart_notes !== "Not publicly listed" && (
        <div className="kv-item">
          <dt>Walking &amp; Carts</dt>
          <dd>{course.walking_or_cart_notes}</dd>
        </div>
      )}

      <div>
        <div className="stat-label" style={{ marginBottom: "0.45rem" }}>
          On-Site Facilities
        </div>
        <ul className="facility-list">
          {course.facilities.map((item) => (
            <li key={item.name} className="facility-row">
              <span>
                {item.name}
                {item.notes && <span className="facility-note">{item.notes}</span>}
              </span>
              <span className={`status-label status-${item.availability}`}>
                {item.availability}
              </span>
            </li>
          ))}
        </ul>
      </div>

      {course.citations.length > 0 && (
        <div className="citations">
          <span>Sources:</span>
          {course.citations.slice(0, 5).map((cite) => (
            <a key={cite.url} href={cite.url} target="_blank" rel="noreferrer">
              {cite.title}
            </a>
          ))}
        </div>
      )}
    </article>
  );
}
