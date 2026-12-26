import { lazy, Suspense } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { PageSkeleton } from './components/ui/Skeleton';
import { FilterProvider } from './context/FilterProvider';
import { ToastProvider } from './context/ToastProvider';
import { AppLayout } from './layouts/AppLayout';

const OverviewPage = lazy(() => import('./pages/OverviewPage'));
const CityPerformancePage = lazy(() => import('./pages/CityPerformancePage'));
const NightDayPage = lazy(() => import('./pages/NightDayPage'));
const UnitEconomicsPage = lazy(() => import('./pages/UnitEconomicsPage'));
const ExperimentAnalysisPage = lazy(() => import('./pages/ExperimentAnalysisPage'));
const CustomerBehaviourPage = lazy(() => import('./pages/CustomerBehaviourPage'));
const ForecastingPage = lazy(() => import('./pages/ForecastingPage'));
const AssistantPage = lazy(() => import('./pages/AssistantPage'));
const ReportsQualityPage = lazy(() => import('./pages/ReportsQualityPage'));

export function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <FilterProvider>
          <AppLayout>
            <Suspense fallback={<PageSkeleton cards={5} />}>
              <Routes>
                <Route path="/" element={<OverviewPage />} />
                <Route path="/cities" element={<CityPerformancePage />} />
                <Route path="/night-day" element={<NightDayPage />} />
                <Route path="/unit-economics" element={<UnitEconomicsPage />} />
                <Route path="/experiments" element={<ExperimentAnalysisPage />} />
                <Route path="/customers" element={<CustomerBehaviourPage />} />
                <Route path="/forecasting" element={<ForecastingPage />} />
                <Route path="/assistant" element={<AssistantPage />} />
                <Route path="/reports-quality" element={<ReportsQualityPage />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Routes>
            </Suspense>
          </AppLayout>
        </FilterProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}

export default App;
