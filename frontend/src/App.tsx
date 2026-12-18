import { useEffect, useState } from "react";
import { Bookmark, Check, Download, ExternalLink, Loader2, MessageSquare } from "lucide-react";
import { api } from "./api";
import { formatEuDate } from "./utils/formatDate";
import { BookingOptions } from "./components/BookingOptions";
import { ChatDrawer } from "./components/ChatDrawer";
import { CourseMap } from "./components/CourseMap";
import { CourseNews } from "./components/CourseNews";
import { CourseOverview } from "./components/CourseOverview";
import { DriveLogistics } from "./components/DriveLogistics";
import { EmptyState } from "./components/EmptyState";
import { Header } from "./components/Header";
import { HitlConfirmModal } from "./components/HitlConfirmModal";
import { ProfileModal } from "./components/ProfileModal";
import { SavedCompare } from "./components/SavedCompare";
import { TraceDrawer } from "./components/TraceDrawer";
import { TripSearchBar } from "./components/TripSearchBar";
import { WeatherOutfit } from "./components/WeatherOutfit";
import type {
  BookingHoldRequest,
  BookingOption,
  ChatMessage,
  CourseDossier,
  GolferProfile,
  TraceEvent,
} from "./types";

const USER_ID = "default-golfer";

function defaultPlayDate(): string {
  const d = new Date();
  d.setDate(d.getDate() + 3);
  return d.toISOString().slice(0, 10);
}

const DEFAULT_PROFILE: GolferProfile = {
  user_id: USER_ID,
  display_alias: "Travelling Golfer",
  handicap_index: null,
  mobility_preference: "walking",
  needs_club_rental: false,
  preferred_warmup_minutes: 45,
  outfit_sensitivity: "balanced",
  preferred_currency: "EUR",
  notes: "",
};

const PARALLEL_AGENTS = [
  { name: "CourseProfileAgent", role: "Holes, slope, facilities" },
  { name: "WeatherOutfitAgent", role: "Open-Meteo forecast & attire" },
  { name: "BookingOptionsAgent", role: "Published fees & booking links" },
  { name: "CourseNewsAgent", role: "History, tournaments, players" },
  { name: "DriveLogisticsAgent", role: "OSRM route & departure time" },
];

export default function App() {
  const [activeView, setActiveView] = useState<"dossier" | "saved">("dossier");
  const [courseName, setCourseName] = useState("");
  const [playDate, setPlayDate] = useState(defaultPlayDate);
  const [playDates, setPlayDates] = useState<string[]>(() => [defaultPlayDate()]);
  const [hotelLocation, setHotelLocation] = useState("");
  const [preferredTeeTime, setPreferredTeeTime] = useState("09:00");
  const [warmupMinutes, setWarmupMinutes] = useState(45);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [dossier, setDossier] = useState<CourseDossier | null>(null);
  const [sessionId, setSessionId] = useState("");
  const [traceId, setTraceId] = useState("");
  const [traces, setTraces] = useState<TraceEvent[]>([]);

  const [savedCourses, setSavedCourses] = useState<CourseDossier[]>([]);
  const [justSaved, setJustSaved] = useState(false);
  const [exportingPdf, setExportingPdf] = useState(false);
  const [profile, setProfile] = useState<GolferProfile>(DEFAULT_PROFILE);

  const [chatOpen, setChatOpen] = useState(false);
  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [chatSending, setChatSending] = useState(false);
  const [traceOpen, setTraceOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [holdDraft, setHoldDraft] = useState<BookingHoldRequest | null>(null);

  useEffect(() => {
    api
      .listSavedCourses(USER_ID)
      .then(setSavedCourses)
      .catch(() => {});
    api
      .getProfile(USER_ID)
      .then((p) => {
        setProfile(p);
        setWarmupMinutes(p.preferred_warmup_minutes);
      })
      .catch(() => {});
  }, []);

  const handleFieldChange = (field: string, value: string | number) => {
    if (field === "courseName") setCourseName(String(value));
    if (field === "playDate") {
      const iso = String(value);
      setPlayDates((prev) => {
        const replaced = prev.map((d) => (d === playDate ? iso : d));
        const unique = Array.from(new Set(replaced.length > 0 ? replaced : [iso])).sort();
        return unique.slice(0, 7);
      });
      setPlayDate(iso);
    }
    if (field === "hotelLocation") setHotelLocation(String(value));
    if (field === "preferredTeeTime") setPreferredTeeTime(String(value));
    if (field === "warmupMinutes") setWarmupMinutes(Number(value));
  };

  const handleAddDate = (isoDate: string) => {
    setPlayDates((prev) => {
      if (prev.length >= 7 || !isoDate || prev.includes(isoDate)) return prev;
      return [...prev, isoDate].sort();
    });
  };

  const handleRemoveDate = (isoDate: string) => {
    setPlayDates((prev) => {
      if (prev.length <= 1) return prev;
      const next = prev.filter((d) => d !== isoDate);
      if (playDate === isoDate && next[0]) setPlayDate(next[0]);
      return next;
    });
  };

  const handleResearch = async () => {
    setActiveView("dossier");
    setLoading(true);
    setError("");
    setJustSaved(false);
    try {
      const sortedDates = Array.from(new Set([playDate, ...playDates])).sort().slice(0, 7);
      const result = await api.researchCourse({
        course_name: courseName.trim(),
        play_date: sortedDates[0],
        play_dates: sortedDates,
        hotel_location: hotelLocation.trim(),
        preferred_tee_time: preferredTeeTime,
        warmup_minutes: warmupMinutes,
        user_id: USER_ID,
      });
      setDossier(result.dossier);
      setSessionId(result.session_id);
      setTraceId(result.trace_id);
      setTraces(result.traces);
      setChatMessages([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to prepare course dossier.");
    } finally {
      setLoading(false);
    }
  };

  const handleSaveCourse = async () => {
    if (!dossier) return;
    try {
      const saved = await api.saveCourse(USER_ID, dossier);
      setSavedCourses((prev) => [saved, ...prev.filter((c) => c.dossier_id !== saved.dossier_id)]);
      setJustSaved(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save course.");
    }
  };

  const handleExportPdf = async () => {
    if (!dossier) return;
    setExportingPdf(true);
    setError("");
    try {
      await api.exportDossierPdf(dossier);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not export PDF.");
    } finally {
      setExportingPdf(false);
    }
  };

  const handleExportSinglePdf = async (target: CourseDossier) => {
    setError("");
    try {
      await api.exportDossierPdf(target);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not export PDF.");
    }
  };

  const handleExportTripPdf = async (targets: CourseDossier[], title: string) => {
    setError("");
    try {
      await api.exportTripPdf(targets, title);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not export trip PDF.");
    }
  };

  const handleDeleteSaved = async (dossierId: string) => {
    try {
      await api.deleteSavedCourse(USER_ID, dossierId);
      setSavedCourses((prev) => prev.filter((c) => c.dossier_id !== dossierId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove saved course.");
    }
  };

  const handleSendChat = async (text: string) => {
    const userMsg: ChatMessage = { id: `u-${Date.now()}`, role: "user", text };
    setChatMessages((prev) => [...prev, userMsg]);
    setChatSending(true);
    try {
      const res = await api.sendChat({
        message: text,
        session_id: sessionId || `session-${Date.now()}`,
        user_id: USER_ID,
        course_context: dossier?.course.course_name ?? "",
      });
      setSessionId(res.session_id);
      setTraceId(res.trace_id);
      setTraces((prev) => [...res.traces, ...prev].slice(0, 100));
      setChatMessages((prev) => [
        ...prev,
        {
          id: `a-${Date.now()}`,
          role: "assistant",
          text: res.reply,
          pending_confirmation: res.pending_confirmation,
        },
      ]);
    } catch (err) {
      setChatMessages((prev) => [
        ...prev,
        {
          id: `e-${Date.now()}`,
          role: "assistant",
          text: err instanceof Error ? err.message : "Chat request failed.",
        },
      ]);
    } finally {
      setChatSending(false);
    }
  };

  const handleConfirmChatTool = async (confirmationId: string, approved: boolean) => {
    setChatSending(true);
    try {
      const res = await api.confirmTool({
        session_id: sessionId,
        user_id: USER_ID,
        confirmation_id: confirmationId,
        approved,
      });
      setChatMessages((prev) => [
        ...prev.map((m) =>
          m.pending_confirmation?.confirmation_id === confirmationId
            ? { ...m, pending_confirmation: null }
            : m
        ),
        { id: `c-${Date.now()}`, role: "assistant", text: res.reply },
      ]);
    } finally {
      setChatSending(false);
    }
  };

  const openHoldModal = (option?: BookingOption) => {
    if (!dossier) return;
    setHoldDraft({
      course_name: dossier.course.course_name,
      course_location: dossier.course.location,
      play_date: dossier.target_date,
      tee_time: preferredTeeTime || "09:00",
      players: 1,
      booking_channel: option?.channel_name ?? "Official Course Website",
      booking_url: option?.booking_url || dossier.course.official_website || "",
      estimated_green_fee: option?.published_price ?? "Confirm on booking link",
      estimated_duration_minutes: 255,
      departure_time: dossier.drive.recommended_departure_time || "",
      notes: "",
    });
  };

  return (
    <div className="app-shell">
      <Header
        activeView={activeView}
        savedCount={savedCourses.length}
        traceCount={traces.length}
        onNavigate={setActiveView}
        onOpenProfile={() => setProfileOpen(true)}
        onOpenTrace={() => setTraceOpen(true)}
      />

      <main className="main-content">
        <div className="container">
          <TripSearchBar
            courseName={courseName}
            playDate={playDate}
            playDates={playDates}
            hotelLocation={hotelLocation}
            preferredTeeTime={preferredTeeTime}
            warmupMinutes={warmupMinutes}
            loading={loading}
            onChange={handleFieldChange}
            onAddDate={handleAddDate}
            onRemoveDate={handleRemoveDate}
            onSubmit={handleResearch}
          />

          {error && <div className="error-banner">{error}</div>}

          {activeView === "saved" ? (
            <SavedCompare
              courses={savedCourses}
              onOpen={(item) => {
                setDossier(item);
                setCourseName(item.course.course_name);
                setPlayDate(item.target_date);
                setPlayDates(
                  item.target_dates && item.target_dates.length > 0
                    ? item.target_dates
                    : [item.target_date]
                );
                setActiveView("dossier");
              }}
              onDelete={handleDeleteSaved}
              onExportSinglePdf={handleExportSinglePdf}
              onExportTripPdf={handleExportTripPdf}
            />
          ) : loading ? (
            <section className="loading-card" aria-live="polite">
              <h2>Compiling your dossier</h2>
              <p>
                Dispatching five specialist agents in parallel for{" "}
                <strong>{courseName}</strong>, then synthesizing and verifying citations.
              </p>
              <div className="agent-progress-list">
                {PARALLEL_AGENTS.map((a) => (
                  <div key={a.name} className="agent-progress-item">
                    <span>
                      <strong>{a.name}</strong> · {a.role}
                    </span>
                    <Loader2 size={14} className="spin" />
                  </div>
                ))}
              </div>
            </section>
          ) : !dossier ? (
            <EmptyState
              onSelectExample={(c, h) => {
                setCourseName(c);
                setHotelLocation(h);
              }}
            />
          ) : (
            <section aria-label="Course dossier">
              <div className="dossier-hero">
                <div>
                  <div className="dossier-kicker">
                    Course Dossier ·{" "}
                    {dossier.target_dates && dossier.target_dates.length > 1
                      ? `${formatEuDate(dossier.target_dates[0])} – ${formatEuDate(dossier.target_dates[dossier.target_dates.length - 1])} (${dossier.target_dates.length} dates)`
                      : formatEuDate(dossier.target_date)}
                  </div>
                  <h1>{dossier.course.course_name}</h1>
                  <div className="dossier-meta-line">
                    <span>{dossier.course.location}</span>
                    {dossier.course.official_website && (
                      <a
                        href={dossier.course.official_website}
                        target="_blank"
                        rel="noreferrer"
                      >
                        Official Website <ExternalLink size={12} />
                      </a>
                    )}
                  </div>
                </div>

                <div className="dossier-actions">
                  <button
                    id="btn-export-pdf"
                    type="button"
                    className="btn btn-secondary"
                    onClick={handleExportPdf}
                    disabled={exportingPdf}
                  >
                    {exportingPdf ? <Loader2 size={15} className="spin" /> : <Download size={15} />}
                    {exportingPdf ? "Exporting…" : "Export PDF"}
                  </button>
                  <button
                    id="btn-save-course"
                    type="button"
                    className="btn btn-secondary"
                    onClick={handleSaveCourse}
                  >
                    {justSaved ? <Check size={15} /> : <Bookmark size={15} />}
                    {justSaved ? "Saved to Trip" : "Save to Trip"}
                  </button>
                  <button
                    id="btn-open-chat-hero"
                    type="button"
                    className="btn btn-primary"
                    onClick={() => setChatOpen(true)}
                  >
                    <MessageSquare size={15} />
                    Ask Concierge
                  </button>
                </div>
              </div>

              {dossier.concierge_tip && (
                <div className="concierge-note">
                  <span className="concierge-note-label">Concierge Note</span>
                  <p>{dossier.concierge_tip}</p>
                </div>
              )}

              <div className="dossier-grid">
                <CourseOverview course={dossier.course} />
                <WeatherOutfit
                  weather={dossier.weather}
                  weatherByDate={dossier.weather_by_date}
                />
                <CourseMap
                  courseName={dossier.course.course_name}
                  location={dossier.course.location}
                  coordinates={dossier.course.coordinates ?? dossier.drive.destination_coords}
                  courseMapUrl={dossier.course.course_map_url}
                />
                <BookingOptions booking={dossier.booking} onRequestHold={openHoldModal} />
                <DriveLogistics drive={dossier.drive} />
                <CourseNews news={dossier.news} />
              </div>

              {dossier.quality_audit && (
                <div className="audit-bar">
                  <span>
                    Self-eval audit:{" "}
                    <strong>{dossier.quality_audit.passed ? "Passed" : "Review advised"}</strong> (
                    {Math.round(dossier.quality_audit.confidence_score * 100)}% confidence) —{" "}
                    {dossier.quality_audit.notes}
                  </span>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => setTraceOpen(true)}
                  >
                    Inspect Trace
                  </button>
                </div>
              )}
            </section>
          )}
        </div>
      </main>

      {!chatOpen && (
        <button
          id="btn-fab-chat"
          type="button"
          className="btn btn-primary fab-chat"
          onClick={() => setChatOpen(true)}
        >
          <MessageSquare size={16} />
          Concierge Chat
        </button>
      )}

      <ChatDrawer
        open={chatOpen}
        courseName={dossier?.course.course_name ?? ""}
        messages={chatMessages}
        sending={chatSending}
        onClose={() => setChatOpen(false)}
        onSend={handleSendChat}
        onConfirmTool={handleConfirmChatTool}
      />

      <TraceDrawer
        open={traceOpen}
        traceId={traceId}
        traces={traces}
        onClose={() => setTraceOpen(false)}
      />

      {holdDraft && (
        <HitlConfirmModal
          initial={holdDraft}
          onClose={() => setHoldDraft(null)}
          onConfirm={(payload) => api.createBookingHold(payload)}
        />
      )}

      {profileOpen && (
        <ProfileModal
          profile={profile}
          onClose={() => setProfileOpen(false)}
          onSave={async (updated) => {
            const saved = await api.updateProfile(updated);
            setProfile(saved);
            setWarmupMinutes(saved.preferred_warmup_minutes);
          }}
        />
      )}
    </div>
  );
}
