import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link, Route, Routes } from "react-router-dom";
import { MeProvider } from "./api/useMe";
import Layout from "./components/Layout";
import Admin from "./pages/Admin";
import Cinematic from "./pages/Cinematic";
import Talking from "./pages/Talking";
import Create from "./pages/Create";
import Credits from "./pages/Credits";
import Home from "./pages/Home";
import JobPage from "./pages/JobPage";
import Login from "./pages/Login";
import MyVideos from "./pages/MyVideos";
import "./styles/index.css";

function NotFound() {
  return (
    <p className="text-lg">
      This page doesn't exist.{" "}
      <Link to="/" className="font-bold text-peacock underline">
        Go home
      </Link>
    </p>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <MeProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Home />} />
            <Route path="create" element={<Create />} />
            <Route path="cinematic" element={<Cinematic />} />
            <Route path="talking" element={<Talking />} />
            <Route path="jobs/:id" element={<JobPage />} />
            <Route path="videos" element={<MyVideos />} />
            <Route path="admin" element={<Admin />} />
            <Route path="login" element={<Login />} />
            <Route path="credits" element={<Credits />} />
            <Route path="*" element={<NotFound />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </MeProvider>
  </StrictMode>,
);
