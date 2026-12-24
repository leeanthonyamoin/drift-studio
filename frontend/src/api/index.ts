// Typed calls to the backend. Shapes come from src/api/schema.d.ts, generated from the
// backend's OpenAPI schema with `npm run gen:api`. Never edit the generated file by hand.

import { del, get, patch, post, put } from "./client";
import type { components } from "./schema";

export { ApiError } from "./client";

type S = components["schemas"];
export type Home = S["HomeOut"];
export type Schedule = S["ClassScheduleOut"];
export type ScheduleClass = S["ScheduleClass"];
export type Contact = S["ContactOut"];
export type Rental = S["RentalOut"];
export type Faqs = S["FaqsOut"];
export type Owner = S["OwnerOut"];
export type Summary = S["SummaryOut"];
export type Lead = S["LeadOut"];
export type Leads = S["LeadsOut"];
export type ConversationSummary = S["ConversationSummary"];
export type Conversation = S["ConversationOut"];
export type OwnerClass = S["ClassOut"];
export type ClassIn = S["ClassIn"];
export type Coach = S["CoachOut"];
export type CoachIn = S["CoachIn"];
export type ClassBookingIn = S["ClassBookingIn"];
export type ClassBooked = S["ClassBookingOut"];
export type OwnerClassBooking = S["OwnerClassBookingOut"];
export type OwnerClassBookingIn = S["OwnerClassBookingIn"];
export type BookingSchedule = S["BookingScheduleOut"];
export type RoomOption = S["SpaceOption"];
export type Booking = S["BookingOut"];
export type BookingIn = S["BookingIn"];
export type StudioDetails = S["StudioOut"];
export type Venue = S["VenueDetailsOut"];
export type Room = S["RoomOut"];
export type VenueIn = S["VenueIn"];
export type RoomIn = S["RoomIn"];
export type OwnerFaq = S["FaqOut"];
export type FaqIn = S["FaqIn"];
export type OwnerAnnouncement = S["AnnouncementOut"];
export type AnnouncementIn = S["AnnouncementIn"];
export type DataHealth = S["DataHealthOut"];
export type Embed = S["EmbedOut"];

export const publicApi = {
  home: () => get<Home>("/public/home"),
  classes: () => get<Schedule>("/public/classes"),
  bookClass: (classId: number, body: ClassBookingIn) => post<ClassBooked>(`/public/classes/${classId}/bookings`, body),
  contact: () => get<Contact>("/public/contact"),
  rental: () => get<Rental>("/public/rental"),
  faqs: () => get<Faqs>("/public/faqs"),
};

export const authApi = {
  login: (username: string, password: string, code = "") => post<Owner>("/auth/login", { username, password, code }),
  logout: () => post<void>("/auth/logout"),
  me: () => get<Owner>("/auth/me"),
};

export const ownerApi = {
  summary: () => get<Summary>("/owner/summary"),

  leads: (kind?: string) => get<Leads>(kind ? `/owner/leads?kind=${encodeURIComponent(kind)}` : "/owner/leads"),
  setLeadStatus: (id: number, status: string) => patch<Lead>(`/owner/leads/${id}`, { status }),
  deleteLead: (id: number) => del(`/owner/leads/${id}`),
  conversations: () => get<ConversationSummary[]>("/owner/conversations"),
  conversation: (id: string) => get<Conversation>(`/owner/conversations/${encodeURIComponent(id)}`),
  deleteConversation: (id: string) => del(`/owner/conversations/${encodeURIComponent(id)}`),

  classes: () => get<OwnerClass[]>("/owner/classes"),
  addClass: (body: ClassIn) => post<OwnerClass>("/owner/classes", body),
  saveClass: (id: number, body: ClassIn) => put<OwnerClass>(`/owner/classes/${id}`, body),
  removeClass: (id: number) => del(`/owner/classes/${id}`),

  coaches: () => get<Coach[]>("/owner/coaches"),
  addCoach: (body: CoachIn) => post<Coach>("/owner/coaches", body),
  saveCoach: (id: number, body: CoachIn) => put<Coach>(`/owner/coaches/${id}`, body),
  removeCoach: (id: number) => del(`/owner/coaches/${id}`),

  classBookings: () => get<OwnerClassBooking[]>("/owner/class-bookings"),
  addClassBooking: (body: OwnerClassBookingIn) => post<OwnerClassBooking>("/owner/class-bookings", body),
  cancelClassBooking: (id: number) => del(`/owner/class-bookings/${id}`),

  bookings: () => get<BookingSchedule>("/owner/bookings"),
  addBooking: (body: BookingIn) => post<Booking>("/owner/bookings", body),
  removeBooking: (id: number) => del(`/owner/bookings/${id}`),
  bookRequest: (leadId: number, spaceId: string | null) =>
    post<Booking>(`/owner/bookings/from-request/${leadId}`, { space_id: spaceId }),

  studio: () => get<StudioDetails>("/owner/studio"),
  saveFacts: (values: Record<string, string>) => patch<{ changed: number }>("/owner/studio/facts", { values }),
  saveVenue: (id: string, body: VenueIn) => put<Venue>(`/owner/studio/venues/${encodeURIComponent(id)}`, body),
  saveRoom: (id: string, body: RoomIn) => put<Room>(`/owner/studio/rooms/${encodeURIComponent(id)}`, body),

  faqs: () => get<OwnerFaq[]>("/owner/faqs"),
  addFaq: (body: FaqIn) => post<OwnerFaq>("/owner/faqs", body),
  saveFaq: (id: string, body: FaqIn) => put<OwnerFaq>(`/owner/faqs/${encodeURIComponent(id)}`, body),
  deleteFaq: (id: string) => del(`/owner/faqs/${encodeURIComponent(id)}`),

  announcements: () => get<OwnerAnnouncement[]>("/owner/announcements"),
  addAnnouncement: (body: AnnouncementIn) => post<OwnerAnnouncement>("/owner/announcements", body),
  removeAnnouncement: (id: number) => del(`/owner/announcements/${id}`),

  dataHealth: () => get<DataHealth>("/owner/data-health"),
  sync: () => post<unknown>("/owner/sync"),
  embed: () => get<Embed>("/owner/embed"),
};
