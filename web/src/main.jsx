import React from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import "./theme.css";
import Layout from "./Layout.jsx";
import Today from "./pages/Today.jsx";
import Customers from "./pages/Customers.jsx";
import Customer from "./pages/Customer.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import NewOffer from "./pages/NewOffer.jsx";
import Settings from "./pages/Settings.jsx";
import Space from "./pages/Space.jsx";

// The URL picks the screen. /Client?t=<token> is the customer space: the same link as the first version,
// so the WhatsApp messages already sent keep working.
createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/Client" element={<Space />} />
        <Route element={<Layout />}>
          <Route path="/" element={<Today />} />
          <Route path="/clients" element={<Customers />} />
          <Route path="/clients/:id" element={<Customer />} />
          <Route path="/tableau" element={<Dashboard />} />
          <Route path="/devis" element={<NewOffer />} />
          <Route path="/reglages" element={<Settings />} />
          <Route path="*" element={<Today />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </React.StrictMode>,
);
