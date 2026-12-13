import { createRoot } from 'react-dom/client';
import App from './App';
import * as serviceWorkerRegistration from './serviceWorkerRegistration';
import { RecoilRoot } from 'recoil';
import { HashRouter } from 'react-router-dom';

const container = document.getElementById('root');
const root = createRoot(container as Element);

// HashRouter keeps routes in the URL fragment, so reloading a page never asks the server for an unknown path.
root.render(
  <RecoilRoot>
    <HashRouter>
      <App />
    </HashRouter>
  </RecoilRoot>,
);

serviceWorkerRegistration.register();
