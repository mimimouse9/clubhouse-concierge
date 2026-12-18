export interface SourceCitation {
  title: string;
  url: string;
}

export interface FacilityItem {
  name: string;
  availability: "available" | "unavailable" | "limited" | "unverified";
  notes: string;
}

export interface CourseProfile {
  course_name: string;
  location: string;
  official_website: string;
  course_map_url?: string;
  coordinates?: CoordinatePoint | null;
  holes: number | null;
  par: number | null;
  yardage_or_length: string;
  slope_rating: string;
  course_rating: string;
  difficulty_level: string;
  course_style: string;
  expected_round_duration: string;
  dress_code: string;
  walking_or_cart_notes: string;
  summary: string;
  facilities: FacilityItem[];
  citations: SourceCitation[];
}

export interface WeatherWindow {
  label: string;
  temp_c: number;
  feels_like_c: number;
  precipitation_probability_pct: number;
  wind_kmh: number;
  wind_gust_kmh: number | null;
  condition: string;
}

export interface WeatherOutfitBrief {
  target_date: string;
  data_mode: "forecast" | "outside_forecast_window" | "unavailable";
  summary: string;
  temp_min_c: number | null;
  temp_max_c: number | null;
  precipitation_probability_max_pct: number | null;
  wind_speed_max_kmh: number | null;
  uv_index_max: number | null;
  sunrise: string;
  sunset: string;
  windows: WeatherWindow[];
  outfit_recommendations: string[];
  packing_checklist: string[];
  source: string;
}

export interface BookingOption {
  channel_name: string;
  rate_label: string;
  published_price: string;
  availability_note: string;
  booking_url: string;
  includes_notes: string;
}

export interface BookingBrief {
  live_inventory_verified: boolean;
  honesty_notice: string;
  booking_window: string;
  handicap_requirement: string;
  pro_shop_phone: string;
  pro_shop_email: string;
  options: BookingOption[];
  citations: SourceCitation[];
}

export interface NewsHighlight {
  headline: string;
  category: "famous_player" | "tournament" | "news" | "architecture" | "renovation";
  date_or_year: string;
  summary: string;
  source_title: string;
  source_url: string;
}

export interface CourseNewsBrief {
  famous_players_noted: string[];
  major_tournaments_hosted: string[];
  highlights: NewsHighlight[];
  citations: SourceCitation[];
}

export interface CoordinatePoint {
  latitude: number;
  longitude: number;
}

export interface DriveLogistics {
  status: "ok" | "not_requested" | "unavailable";
  origin_label: string;
  destination_label: string;
  distance_km: number | null;
  distance_miles: number | null;
  duration_minutes: number | null;
  recommended_buffer_minutes: number;
  warmup_minutes: number;
  preferred_tee_time: string;
  recommended_departure_time: string;
  origin_coords: CoordinatePoint | null;
  destination_coords: CoordinatePoint | null;
  route_geometry: [number, number][];
  google_maps_url: string;
  osm_directions_url: string;
  notes: string;
  source: string;
}

export interface QualityAudit {
  passed: boolean;
  confidence_score: number;
  fabrications_detected: boolean;
  missing_fields: string[];
  notes: string;
}

export interface CourseDossier {
  dossier_id: string;
  created_at: string;
  target_date: string;
  target_dates?: string[];
  course: CourseProfile;
  weather: WeatherOutfitBrief;
  weather_by_date?: WeatherOutfitBrief[];
  booking: BookingBrief;
  news: CourseNewsBrief;
  drive: DriveLogistics;
  concierge_tip: string;
  quality_audit: QualityAudit | null;
}

export interface GolferProfile {
  user_id: string;
  display_alias: string;
  handicap_index: number | null;
  mobility_preference: "walking" | "pull_trolley" | "buggy_cart" | "caddie" | "no_preference";
  needs_club_rental: boolean;
  preferred_warmup_minutes: number;
  outfit_sensitivity: "runs_cold" | "balanced" | "runs_warm";
  preferred_currency: string;
  notes: string;
}

export interface BookingHoldRequest {
  course_name: string;
  course_location: string;
  play_date: string;
  tee_time: string;
  players: number;
  booking_channel: string;
  booking_url: string;
  estimated_green_fee: string;
  estimated_duration_minutes: number;
  departure_time: string;
  notes: string;
}

export interface BookingHoldRecord {
  hold_id: string;
  status: "confirmed_calendar_hold";
  created_at: string;
  request: BookingHoldRequest;
  ics_download_path: string;
  handoff_message: string;
  payment_disclaimer: string;
}

export interface TraceEvent {
  timestamp: string;
  trace_id: string;
  phase:
    | "agent_start"
    | "agent_end"
    | "tool_intent"
    | "tool_outcome"
    | "model_call"
    | "guardrail"
    | "memory";
  actor: string;
  model: string;
  summary: string;
  status: "ok" | "blocked" | "error" | "pending";
  duration_ms: number | null;
  metadata: Record<string, unknown>;
}

export interface PendingConfirmation {
  confirmation_id: string;
  tool_name: string;
  arguments: Record<string, unknown>;
  prompt: string;
}

export interface ResearchRequest {
  course_name: string;
  play_date: string;
  play_dates?: string[];
  hotel_location: string;
  preferred_tee_time: string;
  warmup_minutes: number;
  user_id: string;
}

export interface ResearchResponse {
  session_id: string;
  trace_id: string;
  dossier: CourseDossier;
  traces: TraceEvent[];
}

export interface ChatResponse {
  session_id: string;
  trace_id: string;
  reply: string;
  pending_confirmation: PendingConfirmation | null;
  traces: TraceEvent[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  pending_confirmation?: PendingConfirmation | null;
}
