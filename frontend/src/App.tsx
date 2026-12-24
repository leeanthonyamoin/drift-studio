import { BrowserRouter, Route, Routes } from "react-router";

import { WakingNotice } from "./lib/WakingNotice";
import { AnnouncementsPage } from "./owner/AnnouncementsPage";
import { BookingsPage } from "./owner/BookingsPage";
import { ClassesPage as OwnerClassesPage } from "./owner/ClassesPage";
import { CoachesPage } from "./owner/CoachesPage";
import { ConversationPage } from "./owner/ConversationPage";
import { DataPage } from "./owner/DataPage";
import { EmbedPage } from "./owner/EmbedPage";
import { FaqsPage as OwnerFaqsPage } from "./owner/FaqsPage";
import { LeadsPage } from "./owner/LeadsPage";
import { LoginPage } from "./owner/LoginPage";
import { OwnerLayout } from "./owner/OwnerLayout";
import { StudioPage } from "./owner/StudioPage";
import { AboutPage } from "./site/AboutPage";
import { ClassesPage } from "./site/ClassesPage";
import { ContactPage } from "./site/ContactPage";
import { FaqsPage } from "./site/FaqsPage";
import { HomePage } from "./site/HomePage";
import { PrivacyPage, TermsPage } from "./site/LegalPages";
import { NotFoundPage } from "./site/NotFoundPage";
import { RentalPage } from "./site/RentalPage";
import { SiteLayout } from "./site/SiteLayout";

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<SiteLayout />}>
        <Route index element={<HomePage />} />
        <Route path="about" element={<AboutPage />} />
        <Route path="classes" element={<ClassesPage />} />
        <Route path="rental" element={<RentalPage />} />
        <Route path="contact" element={<ContactPage />} />
        <Route path="faqs" element={<FaqsPage />} />
        <Route path="privacy" element={<PrivacyPage />} />
        <Route path="terms" element={<TermsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
      <Route path="owner_login" element={<LoginPage />} />
      <Route path="owner" element={<OwnerLayout />}>
        <Route index element={<LeadsPage />} />
        <Route path="conversations/:id" element={<ConversationPage />} />
        <Route path="classes" element={<OwnerClassesPage />} />
        <Route path="coaches" element={<CoachesPage />} />
        <Route path="bookings" element={<BookingsPage />} />
        <Route path="studio" element={<StudioPage />} />
        <Route path="faqs" element={<OwnerFaqsPage />} />
        <Route path="announcements" element={<AnnouncementsPage />} />
        <Route path="data" element={<DataPage />} />
        <Route path="embed" element={<EmbedPage />} />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
      <WakingNotice />
    </BrowserRouter>
  );
}
