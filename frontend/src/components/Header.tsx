import { Activity, Bookmark, User } from "lucide-react";

interface HeaderProps {
  activeView: "dossier" | "saved";
  savedCount: number;
  traceCount: number;
  onNavigate: (view: "dossier" | "saved") => void;
  onOpenProfile: () => void;
  onOpenTrace: () => void;
}

export function Header({
  activeView,
  savedCount,
  traceCount,
  onNavigate,
  onOpenProfile,
  onOpenTrace,
}: HeaderProps) {
  return (
    <header className="site-header">
      <div className="container header-inner">
        <button
          id="nav-brand-home"
          type="button"
          className="brand"
          onClick={() => onNavigate("dossier")}
        >
          <span className="brand-name">Clubhouse Concierge</span>
          <span className="brand-sub">Away-Round Dossier</span>
        </button>

        <nav className="header-nav" aria-label="Primary navigation">
          <button
            id="nav-dossier"
            type="button"
            className={`btn btn-ghost btn-sm ${activeView === "dossier" ? "active" : ""}`}
            onClick={() => onNavigate("dossier")}
          >
            Dossier
          </button>
          <button
            id="nav-saved"
            type="button"
            className={`btn btn-ghost btn-sm ${activeView === "saved" ? "active" : ""}`}
            onClick={() => onNavigate("saved")}
          >
            <Bookmark size={14} />
            Saved
            {savedCount > 0 && <span className="count-tag">{savedCount}</span>}
          </button>
          <button
            id="nav-trace"
            type="button"
            className="btn btn-ghost btn-sm"
            onClick={onOpenTrace}
            title="Inspect live ADK agent execution trace"
          >
            <Activity size={14} />
            Trace
            {traceCount > 0 && <span className="count-tag">{traceCount}</span>}
          </button>
          <button
            id="nav-profile"
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={onOpenProfile}
          >
            <User size={14} />
            Profile
          </button>
        </nav>
      </div>
    </header>
  );
}
