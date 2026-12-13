# npm 패키지 보안 권고

기준일: 2026-12-13

## 현재 상태

`npm audit` 기준으로 심각(critical) 0건, 높음(high) 0건이다. 보통(moderate) 권고 7건이 남아 있고, 이 권고가 상위 패키지로 전파되어 audit에는 영향 패키지 22개로 표시된다. 남은 권고는 모두 개발·빌드 도구에 있으며 `ragang/web/`에 배포되는 JavaScript에는 포함되지 않는다.

## 남은 권고

| 패키지 | 권고 | 쓰는 도구 | 남겨 둔 이유 |
| --- | --- | --- | --- |
| `css-what` 6.2.2 | [GHSA-4x64-245j-54h4](https://github.com/advisories/GHSA-4x64-245j-54h4), [GHSA-2xp8-p559-r942](https://github.com/advisories/GHSA-2xp8-p559-r942), [GHSA-9j36-46c5-8qff](https://github.com/advisories/GHSA-9j36-46c5-8qff) | `@svgr/webpack`, `html-webpack-plugin` | 수정 버전은 8.1.0이며 상위 도구가 요구하는 6.x 범위를 벗어난다. 저장소 안의 SVG와 HTML만 처리한다. |
| `glob` 7.2.3, 11.1.0 | [GHSA-c6wh-w8c3-cv3g](https://github.com/advisories/GHSA-c6wh-w8c3-cv3g), [GHSA-3g3m-2fjr-6pw4](https://github.com/advisories/GHSA-3g3m-2fjr-6pw4) | `eslint`, `workbox-build` | ESLint의 메이저 업그레이드가 필요하고 Workbox는 아직 수정 버전을 쓰지 않는다. 빌드 설정에 적힌 경로만 처리한다. |
| `minimatch` 9.0.9, 10.2.6 | [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249), [GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4) | `@typescript-eslint/parser`, `workbox-build` | 수정 버전은 11.x이며 `@typescript-eslint`의 메이저 업그레이드가 필요하다. 외부에서 받은 패턴을 처리하지 않는다. |

## 버전 고정

상위 패키지가 수정 버전을 아직 요구하지 않는 경우 `package.json`의 `overrides`로 지정한다. 상위 패키지가 수정 버전을 직접 쓰면 해당 항목을 지운다.

| 패키지 | 지정 버전 | 쓰는 도구 |
| --- | --- | --- |
| `websocket-driver` | `^0.8.3` | `webpack-dev-server`의 SockJS |
| `uuid` | `^11.1.1` | `webpack-dev-server`의 SockJS |
| `qs` | `^6.17.2` | `webpack-dev-server`의 Express |
| `serialize-javascript` | `^7.1.5` | `css-minimizer-webpack-plugin`, Workbox |
| `minimatch` | `^9.0.9` | `@typescript-eslint/typescript-estree` |

## 업데이트할 때

`npm audit fix`는 권고를 피하려고 패키지를 이전 버전으로 내리기도 한다. 실행한 뒤에는 `package-lock.json`에서 버전이 내려간 패키지가 없는지 확인한다. 특히 Workbox는 `service-worker.js`로 배포된다.

변경 후에는 `npm ci`, `npm test`, `npm run typecheck`, `npm run build`를 실행하고 브라우저에서 화면을 확인한다.
