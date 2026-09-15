import { Navigate, Route, Routes } from "react-router-dom";
import HostLayout from "./pages/HostLayout";
import HostQueuePage from "./pages/HostQueuePage";
import HostReportPage from "./pages/HostReportPage";
import JoinPage from "./pages/JoinPage";
import LoginPage from "./pages/LoginPage";
import TicketPage from "./pages/TicketPage";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Navigate to="/join/demo" replace />} />
      <Route path="/join/:slug" element={<JoinPage />} />
      <Route path="/t/:token" element={<TicketPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/host" element={<HostLayout />}>
        <Route index element={<HostQueuePage />} />
        <Route path="report" element={<HostReportPage />} />
      </Route>
    </Routes>
  );
}
