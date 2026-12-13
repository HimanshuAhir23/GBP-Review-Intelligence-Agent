import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { ToastProvider } from './components/ToastProvider';
import { SidebarLayout } from './layouts/SidebarLayout';
import { DashboardPage } from './pages/DashboardPage';
import { ReviewsPage } from './pages/ReviewsPage';
import { ReviewDetailsPage } from './pages/ReviewDetailsPage';
import { ExcelImportPage } from './pages/ExcelImportPage';
import { AttributeIntelligencePage } from './pages/AttributeIntelligencePage';
import { AttributeConfigPage } from './pages/AttributeConfigPage';
import { ExportsPage } from './pages/ExportsPage';

export const App: React.FC = () => {
  return (
    <ToastProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<SidebarLayout />}>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/reviews" element={<ReviewsPage />} />
            <Route path="/reviews/:id" element={<ReviewDetailsPage />} />
            <Route path="/import" element={<ExcelImportPage />} />
            <Route path="/attributes" element={<AttributeIntelligencePage />} />
            <Route path="/config" element={<AttributeConfigPage />} />
            <Route path="/exports" element={<ExportsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </ToastProvider>
  );
};

export default App;
