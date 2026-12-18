import type {
  BookingHoldRecord,
  BookingHoldRequest,
  ChatResponse,
  CourseDossier,
  GolferProfile,
  ResearchRequest,
  ResearchResponse,
} from "./types";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // keep default detail
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export const api = {
  researchCourse(payload: ResearchRequest): Promise<ResearchResponse> {
    return requestJson<ResearchResponse>("/api/research", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  sendChat(payload: {
    message: string;
    session_id: string;
    user_id: string;
    course_context?: string;
  }): Promise<ChatResponse> {
    return requestJson<ChatResponse>("/api/chat", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  confirmTool(payload: {
    session_id: string;
    user_id: string;
    confirmation_id: string;
    approved: boolean;
  }): Promise<ChatResponse> {
    return requestJson<ChatResponse>("/api/confirm-tool", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  createBookingHold(payload: BookingHoldRequest): Promise<BookingHoldRecord> {
    return requestJson<BookingHoldRecord>("/api/holds", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  listSavedCourses(userId: string): Promise<CourseDossier[]> {
    return requestJson<CourseDossier[]>(`/api/courses?user_id=${encodeURIComponent(userId)}`);
  },

  saveCourse(userId: string, dossier: CourseDossier): Promise<CourseDossier> {
    return requestJson<CourseDossier>(`/api/courses?user_id=${encodeURIComponent(userId)}`, {
      method: "POST",
      body: JSON.stringify(dossier),
    });
  },

  deleteSavedCourse(userId: string, dossierId: string): Promise<{ deleted: boolean }> {
    return requestJson<{ deleted: boolean }>(
      `/api/courses/${encodeURIComponent(dossierId)}?user_id=${encodeURIComponent(userId)}`,
      { method: "DELETE" }
    );
  },

  getProfile(userId: string): Promise<GolferProfile> {
    return requestJson<GolferProfile>(`/api/profile?user_id=${encodeURIComponent(userId)}`);
  },

  updateProfile(profile: GolferProfile): Promise<GolferProfile> {
    return requestJson<GolferProfile>("/api/profile", {
      method: "PUT",
      body: JSON.stringify(profile),
    });
  },

  async exportDossierPdf(dossier: CourseDossier): Promise<void> {
    const response = await fetch("/api/export/pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(dossier),
    });
    if (!response.ok) {
      throw new Error(`PDF export failed (${response.status})`);
    }
    const blob = await response.blob();
    const disposition = response.headers.get("Content-Disposition") ?? "";
    const match = /filename="([^"]+)"/.exec(disposition);
    const filename = match?.[1] ?? "clubhouse-dossier.pdf";
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },

  async exportTripPdf(dossiers: CourseDossier[], tripTitle: string): Promise<void> {
    const response = await fetch("/api/export/trip-pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dossiers, trip_title: tripTitle || "Golf Trip Dossier" }),
    });
    if (!response.ok) {
      throw new Error(`Trip PDF export failed (${response.status})`);
    }
    const blob = await response.blob();
    const disposition = response.headers.get("Content-Disposition") ?? "";
    const match = /filename="([^"]+)"/.exec(disposition);
    const filename = match?.[1] ?? "clubhouse-golf-trip.pdf";
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },
};
