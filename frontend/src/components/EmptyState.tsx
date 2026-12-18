interface EmptyStateProps {
  onSelectExample: (course: string, hotel: string) => void;
}

const EXAMPLE_COURSES = [
  { course: "Old Course at St Andrews, Scotland", hotel: "Rusacks St Andrews" },
  { course: "Pinehurst No. 2, North Carolina", hotel: "The Carolina Hotel, Pinehurst" },
  { course: "Real Club Valderrama, Spain", hotel: "SO/ Sotogrande Spa & Golf Resort" },
  { course: "Torrey Pines South Course, San Diego", hotel: "The Lodge at Torrey Pines" },
];

export function EmptyState({ onSelectExample }: EmptyStateProps) {
  return (
    <section className="empty-state">
      <h1>Every detail before the first tee.</h1>
      <p>
        Enter any golf course and date above. Clubhouse Concierge dispatches five specialist agents
        to compile verified course facts, live weather and outfit guidance, published green fees,
        notable history, and your hotel drive.
      </p>

      <div className="example-chips" aria-label="Example courses">
        {EXAMPLE_COURSES.map((item) => (
          <button
            key={item.course}
            type="button"
            className="chip"
            onClick={() => onSelectExample(item.course, item.hotel)}
          >
            {item.course.split(",")[0]}
          </button>
        ))}
      </div>

      <div className="empty-pillars">
        <div>
          <h3>Strictly Public Sources</h3>
          <p>
            No fabricated tee times or invented specs. Unverified facilities and live slot
            availability are always labeled clearly.
          </p>
        </div>
        <div>
          <h3>Tailored to Your Game</h3>
          <p>
            Save your handicap, walking preference, club-rental needs, and thermal sensitivity once
            — applied automatically in the background.
          </p>
        </div>
        <div>
          <h3>Confirm-First Holds</h3>
          <p>
            Prepare a tentative tee-time hold and download a calendar <code>.ics</code> invite only
            after your explicit approval.
          </p>
        </div>
      </div>
    </section>
  );
}
