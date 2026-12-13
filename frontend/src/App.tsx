import React, { useEffect } from 'react';
import { t, useLanguage } from './i18n';
import { Route, Routes, Navigate } from 'react-router-dom';
import { AppLayout } from './components/Header';
import { DashboardPage } from '@pages/Dashboard';
import { TestQueryPage } from '@pages/TestQuery';
import { SettingsPage } from '@pages/Settings';
import { GlobalStyle } from '@styles/GlobalStyle';
import { socket } from '@apis/socket';
import { useSetRecoilState } from 'recoil';
import { dashboardResultState } from './globals/recoil/atoms';
import { transformData } from './pages/Dashboard/transformData';
import type { ExecutionRequest } from './apis/executionRequests';
import { historyOnly } from './utils/dashboardMode';

/** Application root: owns the shared socket connection, the document language and the routes. */
const App = () => {
  const language = useLanguage();
  useEffect(() => {
    document.documentElement.lang = language;
    document.title = t('RAGANG 평가 도구');
  }, [language]);
  const setRuns = useSetRecoilState(dashboardResultState);
  useEffect(() => {
    const receive = (request: ExecutionRequest) => {
      const data = request.result;
      if (!data?.storage?.states) return;
      const run = transformData({ ...data.storage, ts: data.run_id || data.ts, persisted: data.persisted });
      setRuns((previous) =>
        [...previous.filter((r) => r.runId !== run.runId), run].sort((a, b) => a.date.localeCompare(b.date)),
      );
    };
    socket.on('execution-request', receive);
    socket.subscribe(['rag-result-data']);
    socket.connect();

    return () => {
      socket.off('execution-request', receive);
      socket.disconnect();
    };
  }, [setRuns]);

  return (
    <>
      <GlobalStyle />
      <AppLayout>
        <Routes>
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/test" element={historyOnly ? <Navigate to="/dashboard" replace /> : <TestQueryPage />} />
          <Route path="/run-queries" element={historyOnly ? <Navigate to="/dashboard" replace /> : <SettingsPage />} />
        </Routes>
      </AppLayout>
    </>
  );
};

export default App;
