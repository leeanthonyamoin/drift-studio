import { BrowserRouter, Route, Routes } from "react-router";

import { AnnouncementsPage } from "./owner/AnnouncementsPage";
import { BookingsPage } from "./owner/BookingsPage";
import { ClassesPage as OwnerClassesPage } from "./owner/ClassesPage";
import { ConversationPage } from "./owner/ConversationPage";
import { DataPage } from "./owner/DataPage";
import { EmbedPage } from "./owner/EmbedPage";
import { FaqsPage as OwnerFaqsPage } from "./owner/FaqsPage";
import { LeadsPage } from "./owner/LeadsPage";
import { OwnerLayout } from "./owner/OwnerLayout";
import { StudioPage } from "./owner/StudioPage";
import { ClassesPage } from "./site/ClassesPage";
import { ContactPage } from "./site/ContactPage";
import { FaqsPage } from "./site/FaqsPage";
import { HomePage } from "./site/HomePage";
import { NotFoundPage } from "./site/NotFoundPage";
import { RentalPage } from "./site/RentalPage";
import { SiteLayout } from "./site/SiteLayout";

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<SiteLayout />}>
        <Route index element={<HomePage />} />
        <Route path="classes" element={<ClassesPage />} />
        <Route path="rental" element={<RentalPage />} />
        <Route path="contact" element={<ContactPage />} />
        <Route path="faqs" element={<FaqsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
      <Route path="owner" element={<OwnerLayout />}>
        <Route index element={<LeadsPage />} />
        <Route path="conversations/:id" element={<ConversationPage />} />
        <Route path="classes" element={<OwnerClassesPage />} />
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
    </BrowserRouter>
  );
}
