# 대시보드 빌드 이력

2026-12-13부터 UI 소스는 이 저장소의 `frontend/`에 있다. 그 전 기록의 커밋은 별도 UI 저장소(`RAG-APP-UI`, 이후 `ragang-frontend`)의 것이다.

## 2026-12-20 12개 화면 언어와 국기

UI 소스는 이 저장소 커밋 `294edf717005e28c67b2c94bda3f7e59d91c3feb`의 `frontend/`이다. Node 22.23.5와 npm 10.9.9로 새로 복제한 저장소에서 `npm ci` 후 두 번 빌드했고 두 빌드의 파일과 내용이 모두 같다. UI 테스트 135개와 타입 검사를 통과했다. 화면 언어에 중국어 간체·번체, 일본어, 스페인어, 프랑스어, 독일어, 포르투갈어, 러시아어, 베트남어, 인도네시아어를 더하고 언어 선택에 국기를 붙였다. 지표 설명, 기본 업무 프로필, 판정 안내도 번역했다. 빌드한 화면을 Chromium에서 일본어, 독일어, 번체로 열어 확인했다.

| 파일 | SHA-256 |
| --- | --- |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `662.e0c63d18857bb49a30dd.js` | `b5351d5dd91247c735ed14894ccb73c690f47e8767a6014eb675d4db49a10068` |
| `662.e0c63d18857bb49a30dd.js.LICENSE.txt` | `094c09dd9a1c32399df9c83b9eb719dc338e666f67f79d22b22421ab98722ddc` |
| `662.e0c63d18857bb49a30dd.js.map` | `1fa02711bb401774ceee96dcacce116f5f773ebad6f4f7326a6b3f27de3aa2b4` |
| `index.html` | `8f08dafbae26a62df57da404b35d4681e7e516802506c1746482c00f2e58b7bc` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.042b46d2a2bbd7855941.js` | `08bee379faaac4e1781d918304f82d57c917b9015b9e9bc02d0df3f30edaa85c` |
| `main.042b46d2a2bbd7855941.js.map` | `a26649969b2e16ac5addef83c79ce67b9a4601d2fae1acb247c037e3d4c8e61e` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `41b073fcb3e2aba0bd696613bd0906279ce3600326d2f1a313c04a3f9c2f8c4a` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 2026-12-19 로고에 맞춘 검정 테마

UI 소스는 이 저장소 커밋 `0318481be21e41b337cdf195cbe0956bae6f1dba`의 `frontend/`이다. Node 22.23.5와 npm 10.9.9로 새로 복제한 저장소에서 `npm ci` 후 두 번 빌드했고 두 빌드의 파일과 내용이 모두 같다. UI 테스트 133개와 타입 검사를 통과했다. 강조색을 남색에서 검정으로, 회색을 푸른 기 없는 중립 회색으로 바꾸고, 본문 배경을 연한 도트 그리드로 바꿨다. 사이드바에 RAGANG 워드마크(체크 R)와 SVG 파비콘을 넣었다. 차트 계열 색은 색각 검사를 통과하는 8색으로 바꿨다. 실제 `ragang show --history-only` 서버와 Chrome에서 화면을 확인했다.

| 파일 | SHA-256 |
| --- | --- |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `662.e0c63d18857bb49a30dd.js` | `b5351d5dd91247c735ed14894ccb73c690f47e8767a6014eb675d4db49a10068` |
| `662.e0c63d18857bb49a30dd.js.LICENSE.txt` | `094c09dd9a1c32399df9c83b9eb719dc338e666f67f79d22b22421ab98722ddc` |
| `662.e0c63d18857bb49a30dd.js.map` | `1fa02711bb401774ceee96dcacce116f5f773ebad6f4f7326a6b3f27de3aa2b4` |
| `index.html` | `058d1eb1e0b00ffecd200088e4250257622d7b2aefaf4638d98465c1097076d9` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.3cfe8977c0df9b6c2066.js` | `231e8c300b0c8a4bef0f56496fa5698a5b36a84d050261a5d22c8cd881846d63` |
| `main.3cfe8977c0df9b6c2066.js.map` | `d05ed684a0dc4db7bcd9cada26a86deb7d9b0efc470f9d3a9f24fa5a9a54603b` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `e1a36599beff05e8e9bcc68e6c343bd5e643c9f36b9bf679d747989ca125d774` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 2026-12-18 실시간 기록을 바뀐 부분만 받기

UI 소스는 이 저장소 커밋 `75f494bcd4d69e94a41df37d186d5c3635bb77c5`의 `frontend/`이다. Node 22.23.5와 npm 10.9.9로 `npm ci` 후 두 번 빌드했고 두 빌드의 파일과 내용이 모두 같다. UI 테스트 133개와 타입 검사를 통과했다. `--history-only` 대시보드가 보내는 `partial` 기록 메시지(새 실행, 늘어난 실행의 새 요청, 지운 실행)를 화면의 기록에 합친다. 실제 `ragang show --history-only` 서버와 Chrome에서 실시간 수집 중 화면이 갱신되는지 확인했다.

| 파일 | SHA-256 |
| --- | --- |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `848.2c3b2b1b965bd56c8ef2.js` | `69e79ad9d3d24089d40bd991d4f5e6987486ba9b8892f59fa0f88880998b2300` |
| `848.2c3b2b1b965bd56c8ef2.js.LICENSE.txt` | `094c09dd9a1c32399df9c83b9eb719dc338e666f67f79d22b22421ab98722ddc` |
| `848.2c3b2b1b965bd56c8ef2.js.map` | `98c1a8be2ed34b1623f9bcf062825ce08f3a50ef8d73ce2165bc44585624e495` |
| `index.html` | `f8431260cdce4fe6679cfb3fccddf9460ac7fce02e8c45be5ef1dc9c547b54f6` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `main.fc25d7ffd9e5065a0542.js` | `4cb4e36e6f111a7d2783d6b5eceed6e04833e41e6e06c0bc198f203d449617d3` |
| `main.fc25d7ffd9e5065a0542.js.map` | `1d6811d7b33b4b60740e9a82d0737d681fb1457a6262d7ca5ac21cb4f155b690` |
| `service-worker.js` | `206654a52656d4965830ed01b0cec0a5f6df22cf9fc58a15509aeb99d73373a4` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 2026-12-14 판정 오류 원인과 연결 확인

UI 소스는 이 저장소 커밋 `93a33e8c16e5e27a7d6afc4a684b5816fb3d298f`의 `frontend/`이다. 새로 복제한 저장소에서 Node 26.10.0으로 `npm ci` 후 두 번 빌드했고 두 빌드의 파일과 내용이 모두 같다. UI 테스트 131개와 타입 검사를 통과했다. 실제 `ragang show` 서버와 Chromium에서 llama-cpp-python 0.3.38 서버의 연결 확인과 평가, 잘못된 주소와 모델, 꺼진 서버, 응답 형식을 지원하지 않는 서버를 확인했다.

| 파일 | SHA-256 |
| --- | --- |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `848.2c3b2b1b965bd56c8ef2.js` | `69e79ad9d3d24089d40bd991d4f5e6987486ba9b8892f59fa0f88880998b2300` |
| `848.2c3b2b1b965bd56c8ef2.js.LICENSE.txt` | `094c09dd9a1c32399df9c83b9eb719dc338e666f67f79d22b22421ab98722ddc` |
| `848.2c3b2b1b965bd56c8ef2.js.map` | `98c1a8be2ed34b1623f9bcf062825ce08f3a50ef8d73ce2165bc44585624e495` |
| `index.html` | `f7c96474057b27ed9861224ff594c7b609c619db10d11d813e05e8a4fcf42c29` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.0b148eee06db835041b7.js` | `8e3771c373b2c8d7893cec504fc789346bcfaf7f58b1f98d2e83e0462ccd64ba` |
| `main.0b148eee06db835041b7.js.map` | `2531743aa755ae452cfc84689ac1e410a0c1b1951b32a6a873620078603c676c` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `3d420dc009953ff702a9bb5688114b7b5e781ff5c47193367c29a13c5d11f406` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 2026-12-13 안 쓰는 화면 코드 정리

UI 소스는 이 저장소 커밋 `b5c65c8bb7430713f35d0a517d3b1b5aafd5c7c2`의 `frontend/`이다. 새로 복제한 저장소에서 Node 26.10.0으로 `npm ci` 후 두 번 빌드했고 두 빌드의 파일과 내용이 모두 같다. UI 테스트 128개와 타입 검사를 통과했다. 화면 동작은 바꾸지 않았다.

| 파일 | SHA-256 |
| --- | --- |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `848.2c3b2b1b965bd56c8ef2.js` | `69e79ad9d3d24089d40bd991d4f5e6987486ba9b8892f59fa0f88880998b2300` |
| `848.2c3b2b1b965bd56c8ef2.js.LICENSE.txt` | `094c09dd9a1c32399df9c83b9eb719dc338e666f67f79d22b22421ab98722ddc` |
| `848.2c3b2b1b965bd56c8ef2.js.map` | `98c1a8be2ed34b1623f9bcf062825ce08f3a50ef8d73ce2165bc44585624e495` |
| `index.html` | `db78bbb0adc6db0bc9bf68d838fcdf5d936c7ea0663b81960db6ef2c3bca4c6c` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.52b30ef682c0c8a6651b.js` | `924bc23df1d34e222474b3adea8d3c554d825d16d5be5d838958bd8feb02bc66` |
| `main.52b30ef682c0c8a6651b.js.map` | `5a5213fa484562c224638a5a07186aac7c7b93ad832dbaada3e51c4e82d07077` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `7b2c75a78cf0e265da47e7a9c84b2a0dc9df33e27e2eb7351280cabe9bf58f73` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 2026-12-13 판정 모델 확인과 평가 기록 삭제

UI 소스는 이 저장소 커밋 `a643504a1366d80d1cb9011ea03c087ab6ff254a`의 `frontend/`이다. 새로 복제한 저장소에서 Node 26.10.0으로 `npm ci` 후 두 번 빌드했고 두 빌드의 파일과 내용이 모두 같다. UI 테스트 129개와 타입 검사를 통과했다. 실제 `ragang show` 서버와 Chromium에서 꺼진 판정 서버, 없는 API 키, 기록 삭제와 취소, 함께 지우기를 확인했다.

| 파일 | SHA-256 |
| --- | --- |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `848.2c3b2b1b965bd56c8ef2.js` | `69e79ad9d3d24089d40bd991d4f5e6987486ba9b8892f59fa0f88880998b2300` |
| `848.2c3b2b1b965bd56c8ef2.js.LICENSE.txt` | `094c09dd9a1c32399df9c83b9eb719dc338e666f67f79d22b22421ab98722ddc` |
| `848.2c3b2b1b965bd56c8ef2.js.map` | `98c1a8be2ed34b1623f9bcf062825ce08f3a50ef8d73ce2165bc44585624e495` |
| `index.html` | `b1a92ad5c9e88df302211603081ed63823a2b4c7aa922e93888aa79996cc61c4` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `main.fd5078068a02cd240216.js` | `56f49b5b1a86e7bfad32ccfaf0763983946a6490c75e657ddef9b09003ea1ef6` |
| `main.fd5078068a02cd240216.js.map` | `78f7d10a62ebad7e5bb2ce0ea82e816e56bff6b9d2e988f6e6396847635c19f5` |
| `service-worker.js` | `63e0d91d25a1ca106f8df5952ca4ea905247ad2332cdbddf9910848cbdbd687e` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 2026-12-13 npm 패키지 보안 업데이트

UI 소스는 이 저장소 커밋 `7c25df5ef070c2cbdbfdf1131cc6e51235664cc5`의 `frontend/`이다. Node 26.10.0으로 `npm ci` 후 빌드했고, 다른 폴더에서 한 빌드와 파일 이름·내용이 모두 같다. UI 테스트 127개와 타입 검사를 통과했다. `react-router-dom`을 6.30.6에서 7.18.7로 올렸으며 화면 경로는 그대로다. [남은 보안 권고](../../frontend/DEPENDENCY_RISK.md)

| 파일 | SHA-256 |
| --- | --- |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `848.2c3b2b1b965bd56c8ef2.js` | `69e79ad9d3d24089d40bd991d4f5e6987486ba9b8892f59fa0f88880998b2300` |
| `848.2c3b2b1b965bd56c8ef2.js.LICENSE.txt` | `094c09dd9a1c32399df9c83b9eb719dc338e666f67f79d22b22421ab98722ddc` |
| `848.2c3b2b1b965bd56c8ef2.js.map` | `98c1a8be2ed34b1623f9bcf062825ce08f3a50ef8d73ce2165bc44585624e495` |
| `index.html` | `7c9e65bafc3a923565895dbebe303105635927ad0c78d7a111923881ac9cf14a` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.c0b061b503ec5bfa93f5.js` | `162efb08d6d66d98facdd087bd146ab195d57aa22322d0a04a5148ad34de6fdc` |
| `main.c0b061b503ec5bfa93f5.js.map` | `4e381201ba90fd8a27f9e589a265e9e2073dca5fe522cfeb0441f19254469900` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `c98c2f941a89d69eb11861ff77df13ad8c728d6c6613b24885772c5839673c25` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 2026-12-13 UI 소스를 `frontend/`로 이동

UI 소스는 이 저장소 커밋 `a69b30e472a5c12fd6a0ff443802c70e42c9c903`의 `frontend/`이다. 새로 복제한 저장소에서 Node 26.10.0으로 `npm ci` 후 두 번 빌드했다. 두 빌드 모두 바로 아래 기록한 `ragang/web/` 파일과 이름·내용이 같아 배포 파일은 바꾸지 않았다. UI 테스트 127개와 타입 검사를 통과했다.

## 2026-12-13 안 쓰는 UI 코드 정리

UI 소스는 `meta-gang/ragang-frontend` 커밋 `18ee2067658c03bb72281dcb87cc8d46c033996a`이다. Node 26.10.0과 npm 11.19.1을 사용했다. 커밋에서 새로 받아 `npm ci`한 폴더에서 두 번 빌드했고 두 빌드의 파일과 내용이 모두 일치한다. UI 테스트 127개와 타입 검사를 통과했다. 실제 `ragang show` 서버와 Chromium에서 언어 전환, 판정 모델 선택, 저장된 실행의 재평가를 확인했다. 화면 동작은 바꾸지 않았다.

| 파일 | SHA-256 |
| --- | --- |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `843.54bdf7878d775662b85a.js` | `c9be10cad2a2031402291d10e4decd13def2ca626dfbe1ce5df4da858e1fd7c7` |
| `843.54bdf7878d775662b85a.js.LICENSE.txt` | `45f66c349eb99046f368fd455c7823e4e588f47ca18338c95bec8aba27704134` |
| `843.54bdf7878d775662b85a.js.map` | `d7429e4f4239311178e4a1b3ab888c18340ebe67d66f3db5c70ff91b6f9b68d3` |
| `index.html` | `4a3b9fb72419850b2123cb0af6ef579d3f46b866e388a5a87e6043fa77e276d6` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.34c04b6a0df11c196054.js` | `c400ad580b68478bf7f7081975f31dbd935590144e2349de52c87c2e0a4e935b` |
| `main.34c04b6a0df11c196054.js.map` | `d3e3b914f5286dd5a27c8f3f244d15b0206e9468a09a3f11f28ecbf424a3c1fc` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `b888c2161f3345eef4aa1c09512b3707050c5c0a1b3bd86107c467f828c4ab46` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 2026-12-13 판정 모델 선택과 다국어 화면

UI 소스는 `meta-gang/RAG-APP-UI` 커밋 `6b3f4650fe4fc0607164215372b809a4852afe7d`이다. Node 26.10.0과 npm 11.19.1을 사용했다. 커밋에서 새로 풀어 `npm ci`한 폴더에서 두 번, 작업 트리에서 한 번 빌드했고 세 빌드의 파일과 내용이 모두 일치한다. UI 테스트 127개와 타입 검사를 통과했다. 실제 `ragang show` 서버와 Chromium에서 언어 전환, 판정 모델 선택, 시험용 키 입력, 저장된 실행의 재평가를 확인했다. 판정 응답은 로컬 시험 서버가 만들었고 외부 API는 호출하지 않았다.

| 파일 | SHA-256 |
| --- | --- |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `593.89bb3886ddb50c83412c.js` | `fc96779837091a6c64cf30d4fabeb0828bf2260522ff6f1729369b1c79cfd504` |
| `593.89bb3886ddb50c83412c.js.LICENSE.txt` | `45f66c349eb99046f368fd455c7823e4e588f47ca18338c95bec8aba27704134` |
| `593.89bb3886ddb50c83412c.js.map` | `c85382a7b4e27e4562b71d8738997cf8a30d088270f7f6989f49e512c42147d0` |
| `index.html` | `c73b08b52be3aa6de4e0a4aef727c3d7b8330d1fe8da5f8f63f5cb285f5e912f` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.6d98b6843c8d05150656.js` | `34a53ca4e6aca9fe68419284f30365fe9e401295b3365f5be47ec28d7e81758a` |
| `main.6d98b6843c8d05150656.js.map` | `5091e9180637ec0381c8fe23c7d47564fd49d4342ee0f958abc453c31aafdd24` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `8d5bb9e4a621c36309878f4dcc3f711f071c7b082da49c70817ea9dadb61497c` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 2026-12-12 평가 지표 선택과 결과

UI 소스는 `meta-gang/RAG-APP-UI` 커밋 `93b6943ead377e16aeadbd34d78c043687003cfe`이다. Node 26.7.0과 npm 11.19.0을 사용해 작업 트리와 같은 커밋의 깨끗한 아카이브에서 각각 빌드했다. 두 빌드와 Python 패키지 자산의 파일 이름과 SHA-256이 일치한다.

| 파일 | SHA-256 |
| --- | --- |
| `229.6e5974c0e8e79946ac5b.js` | `fa4a3bce6a68c1e7540a0fd6189e1bd63badbad42e03c433bd509eaf969ff264` |
| `229.6e5974c0e8e79946ac5b.js.LICENSE.txt` | `45f66c349eb99046f368fd455c7823e4e588f47ca18338c95bec8aba27704134` |
| `229.6e5974c0e8e79946ac5b.js.map` | `63b2f017464726f6ec36725cab2baaab22b348592d4b31d178b0868a1adbdd52` |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `index.html` | `d7ec7130e35adbb2d44414e93d33e6ac08e10942dd87195378dfad4ce71498e3` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.6e33cdb022da13625c49.js` | `8430d4a623e08092a6dc5827d9160e025c075e58951251723b9bd097e6085091` |
| `main.6e33cdb022da13625c49.js.map` | `2d5b9b3e693a3142d13eb1910828a137f5981d5a8f5f365fca67fce77c9f1acd` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `288197c057192fb2118643577d3d8ca4cbe0e887300bfa3ad329ce039a99815a` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 복합 질문과 이전 대화를 표시하는 대시보드 빌드

2026-12-11에 UI 커밋 `9b3a4b07d4b022348eac376983aa5e5fe22e3eb5`를 Node 26.7.0, npm 11.19.0으로 빌드했다. UI 테스트 117개와 타입 검사를 통과했다. 커밋에서 새로 풀어 `npm ci`한 빌드와 별도로 실행한 빌드를 비교했고 두 빌드 및 Python 패키지 소스의 파일 12개가 모두 일치했다. [UI 변경](https://github.com/meta-gang/RAG-APP-UI/pull/3)

| 파일 | SHA-256 |
| --- | --- |
| `229.6e5974c0e8e79946ac5b.js` | `fa4a3bce6a68c1e7540a0fd6189e1bd63badbad42e03c433bd509eaf969ff264` |
| `229.6e5974c0e8e79946ac5b.js.LICENSE.txt` | `45f66c349eb99046f368fd455c7823e4e588f47ca18338c95bec8aba27704134` |
| `229.6e5974c0e8e79946ac5b.js.map` | `63b2f017464726f6ec36725cab2baaab22b348592d4b31d178b0868a1adbdd52` |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `index.html` | `99da80cb763eaa4535105291aa9dd42e405e1f1d7e860f1aa8b14ba33b3b21de` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.217534d660a044719f6c.js` | `0523a5e940f7fea4af6663feaeb3c9a98ddc1827b89c415b4f94d4e4de3f66f8` |
| `main.217534d660a044719f6c.js.map` | `fb24fe3f6094490904c0a9eb5c6032edc5568e2ccede5d3097d3f3f799129faa` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `9840269c5fa058a0a7fb5256695ff477f999634d7f4379da06b58f7bb030e140` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 업무 성공·실패 대시보드 빌드

2026-12-11에 `meta-gang/RAG-APP-UI`의 `codex/ragang-ui-2026-modernization` 브랜치에서 커밋 `169fbf2a1670df9a0f2b0b0100d08295b6cf1111`를 빌드했다. UI 테스트 115개와 타입 검사를 통과했다. Node 26.7.0과 npm 11.19.0으로 이 커밋을 별도 디렉터리에 풀어 `npm ci`와 `npm run build`를 실행했다. 두 빌드와 Python 패키지 소스의 자산 12개가 바이트 단위로 일치했다.

| 파일 | SHA-256 |
| --- | --- |
| `229.6e5974c0e8e79946ac5b.js` | `fa4a3bce6a68c1e7540a0fd6189e1bd63badbad42e03c433bd509eaf969ff264` |
| `229.6e5974c0e8e79946ac5b.js.LICENSE.txt` | `45f66c349eb99046f368fd455c7823e4e588f47ca18338c95bec8aba27704134` |
| `229.6e5974c0e8e79946ac5b.js.map` | `63b2f017464726f6ec36725cab2baaab22b348592d4b31d178b0868a1adbdd52` |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `index.html` | `1847ddc06d1259f320a6ef6f4aa3678028218a3e0513f091b34423c5e8d7d470` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.00b091af73ca1b8e5b37.js` | `1036b95f473a5cf3d95c6dbe0da17ca7d4be54f60ed140fa06b54bb8b0d7cc95` |
| `main.00b091af73ca1b8e5b37.js.map` | `c2cc4380fe51880cf87e27f7271282d2bd39c91b50d389e383584bf3d136da61` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `fe1816186c8dd605d03a56cf0bf9a86c0c6c233174babb938fd345605774a492` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 2026-12-11 판정 근거 대시보드 빌드

2026-12-11에 `meta-gang/RAG-APP-UI`의 `codex/ragang-ui-2026-modernization` 브랜치에서 커밋 `c7e02c8f9c544004a85becd4c6ba147c4a3af206`를 빌드했다. UI 테스트 111개와 타입 검사를 통과했다. Node 26.7.0과 npm 11.19.0으로 이 커밋을 별도 디렉터리에 풀어 `npm ci`와 `npm run build`를 실행했다. 두 빌드와 Python 패키지 소스의 자산 12개가 바이트 단위로 일치했다.

| 파일 | SHA-256 |
| --- | --- |
| `229.6e5974c0e8e79946ac5b.js` | `fa4a3bce6a68c1e7540a0fd6189e1bd63badbad42e03c433bd509eaf969ff264` |
| `229.6e5974c0e8e79946ac5b.js.LICENSE.txt` | `45f66c349eb99046f368fd455c7823e4e588f47ca18338c95bec8aba27704134` |
| `229.6e5974c0e8e79946ac5b.js.map` | `63b2f017464726f6ec36725cab2baaab22b348592d4b31d178b0868a1adbdd52` |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `index.html` | `b3e2757501bd765ba6cd9f6e50b8107d828ea983e1b55c9d8d62841219a71681` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.8d59a544881c7ed052cb.js` | `caae03c8fe4e2cf56bcab175ce67d1f565c9de2fe6a50622aeb3db50b95a9d9a` |
| `main.8d59a544881c7ed052cb.js.map` | `2beafd3154df1cadd69032f8a17c4aca689826847ad3870eacea747a618e3531` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `e86803429155c34e9e2e8e76ee5130431c433f1e2ba76f1809bec3772dcf5a88` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 2026-12-04 릴리스의 대시보드 빌드

2026-12-04에 `meta-gang/RAG-APP-UI`의 `codex/ragang-ui-2026-modernization` 브랜치에서 커밋 `3f1892c209e2b09ce517c27bfd4caf8739e6739c`를 빌드했습니다. Node 24.22.3과 npm 11.19.1로 `npm test` 108개와 `npm run typecheck`를 통과했습니다. 커밋을 별도 디렉터리에 풀어 `npm ci`와 `npm run build`를 실행한 뒤 배포 자산 12개의 바이트가 모두 일치하는지 확인했습니다.

| 파일 | SHA-256 |
| --- | --- |
| `229.6e5974c0e8e79946ac5b.js` | `fa4a3bce6a68c1e7540a0fd6189e1bd63badbad42e03c433bd509eaf969ff264` |
| `229.6e5974c0e8e79946ac5b.js.LICENSE.txt` | `45f66c349eb99046f368fd455c7823e4e588f47ca18338c95bec8aba27704134` |
| `229.6e5974c0e8e79946ac5b.js.map` | `63b2f017464726f6ec36725cab2baaab22b348592d4b31d178b0868a1adbdd52` |
| `2bc582461caf4e05b51d42787b901205.woff2` | `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4` |
| `index.html` | `04edcee351c9128ffe3e70b614a3f4e485e57f4eb6355088e51893fcebe5fe21` |
| `licenses/Pretendard-LICENSE.txt` | `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04` |
| `main.271e58882a54c5d66721.js` | `dd63426ac891783bb860aedd245244bc6ed348f45ef6539c87efce5f7867eae0` |
| `main.271e58882a54c5d66721.js.map` | `193c98b2de344f61ca4d7679372627c0e93fd2da46594190a0123cca55a85be3` |
| `main.css` | `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6` |
| `main.css.map` | `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a` |
| `service-worker.js` | `59f1edbe83523dfe9555d701b63f584efc73be7568b9497c4945320518a0a49e` |
| `workbox-39fa566e.js` | `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c` |

## 과거 빌드 기록

### 이전 대시보드 빌드

검증일: 2026-11-03. Source repository: `meta-gang/RAG-APP-UI`.
Source branch: `codex/ragang-ui-2026-modernization`.
Exact source SHA: `07e733466f7440f8b8e4951f54343806022d022c`.

Node 26.10.0 / npm 11.19.1에서 잠금 파일의 의존성을 `npm ci --offline --no-audit --no-fund`로
새로 설치했다. UI 회귀 97개·타입 검사·production build를 통과했다. 커밋한 동일 소스에서
연속 두 build의 전체 12개 파일 SHA-256이 일치했다. 원본 UI와 설치본의 파일 집합·각 해시가 같고,
MANIFEST.in도 같은 명시적 파일 목록으로 갱신했다. 낡은 생성 자산은 교체 전에 작업영역 밖에 보관했다.

## 이번 변경의 계약과 검증

요청 ID는 진행·완료·오류·저장 이력의 상관관계에만 사용한다. 화면에는 짧은 요청 이름을,
접힌 기술 정보에는 원본을 표시한다. 재연결 시 실행 명령을 재전송하지 않는다. 질문 실행과
지표 평가의 의미·원래 단위·평가자 조건·유효한 0점·미평가·반복 실행 기록은 유지한다.

실제 두 브라우저 창의 동일 질문·순차 처리·결과 분리, 실행 중 연결 종료 후 동일 요청 복구,
실패 원인·저장된 실패 그래프·일괄 실행의 정확한 결과 이동을 확인했다. 320·390·768·1280px에서
가로 넘침을 확인했고 모바일 선택란이 너무 좁던 문제를 수정했다. 자세한 증거와 한계는
[요청 연결 검증](../validation/REQUEST_USABILITY_2026.md)에 있다.

Pretendard Variable v1.3.9 WOFF2와 SIL OFL 원문은 앞서 검증한 원본과 같은 바이트다.
외부 CDN을 실행 의존성으로 추가하지 않았다. Index와 service worker의 모든 참조는 같은 build에
존재한다. HTML과 동적 ragang-session.js는 precache하지 않으며 토큰은 build artifact에 넣지 않는다.

명시 단위가 `0 to 1`인 지표의 실시간·실행 추세 축은 `[0,1]`을 기본으로 한다.
범위 밖 관측값은 축을 확장해 보존하며 다른 단위의 범위를 추측하지 않는다.

## 설치 파일 SHA-256

- `2bc582461caf4e05b51d42787b901205.woff2`: `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4`
- `819.d7a7bc6f5542898b10e2.js`: `436b329bc205b10ce78fdd1b218e0301b163d2bf6025720ee5c77f64a0e9ca91`
- `819.d7a7bc6f5542898b10e2.js.LICENSE.txt`: `45f66c349eb99046f368fd455c7823e4e588f47ca18338c95bec8aba27704134`
- `819.d7a7bc6f5542898b10e2.js.map`: `7368c93b2296f2eb18f9712d03510d37738eb048218b854bdc4f8281854aad3e`
- `index.html`: `815d7b54b442a83b57afbcc0649e60d4548b5beb4f75419b006c5effd0f3c076`
- `licenses/Pretendard-LICENSE.txt`: `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04`
- `main.90c45acc2bde2ecee3ff.js`: `d54e6c1a2f6dca110aabb009013d2067757c79e6e70ece759968b274aa02fc61`
- `main.90c45acc2bde2ecee3ff.js.map`: `b1105644ea0b4a28abd101feb49f46288992293b0de5d395dfd5499767b10393`
- `main.css`: `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6`
- `main.css.map`: `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a`
- `service-worker.js`: `233adf94aca01d32fad4f1ddb42218febce5b25dffa1899aebcbe5c57f378388`
- `workbox-39fa566e.js`: `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c`

---

## 이전 설치 기록

### 이전 대시보드 빌드

검증일: 2026-11-03. Source repository: `meta-gang/RAG-APP-UI`.
Source branch: `codex/ragang-ui-2026-modernization`.
Exact source SHA: `e7b865a5645c28c1547c183d245f96cbdaa7e7cf`.

Node 26.10.0 / npm 11.19.1에서 npm ci, UI 회귀 72개, 타입 검사와 production build를 통과했다.
커밋한 동일 소스에서 연속 두 build의 전체 12개 파일 SHA-256이 일치했다.
검증한 전체 파일 집합을 ragang/web/에 설치하고 MANIFEST.in을 같은 명시적 목록으로 갱신했다.
이전 자산은 작업영역 밖에 보관한 뒤 교체했다. 원본 UI와 설치본의 파일 집합·각 해시가 같다.

## 글꼴과 라이선스

Pretendard Variable v1.3.9 원본 WOFF2를 사용한다. 현대한글 11,172자와 가변 글꼴 메타데이터를
검사했으며 실행 시 외부 CDN을 호출하지 않는다. 빌드의 WOFF2가 검증한 원본과 byte-for-byte
같고, licenses/Pretendard-LICENSE.txt도 원문과 같음을 확인했다. 해당 라이선스 파일을 패키지에
포함한다. 소스 저장소의 fonts/Pretendard-metadata.json에 공식 출처와 분석 정보를 기록했다.

## 실행·표시 계약

밝은 패널·반응형 탐색·실행 비교·평가 근거·그래프 확대와 키보드 조작을 검증했다. 내부 계산은
원래 단위와 canonical 평가자 식별자를 사용한다. UI용 이름은 원본 식별자를 바꾸지 않는다.
문서 인용의 검증 여부를 보존하며 미평가를 숫자로 만들지 않는다.

Index와 service worker의 모든 참조 파일이 같은 build 안에 있다. HTML과 동적
ragang-session.js는 precache하지 않는다. 실행별 세션 bootstrap은 로컬 서버가 제공하며
빌드 산출물에 토큰을 넣지 않는다. 과거 화면이 열린 창은 한 번 새로고침해야 할 수 있다.

실제 화면·다섯 페르소나·검증 한계는 [디자인 검증 보고서](../validation/DASHBOARD_REDESIGN_2026.md)에 있다.

## 설치 파일 SHA-256

- `2bc582461caf4e05b51d42787b901205.woff2`: `9599f12fd42fc0bce1cd50b47a0c022e108d7aa64dd0d1bb0ed44f3282d900b4`
- `819.46f14f5bd159e26a7397.js`: `75a20f6cca621140c93cf5428a354520611a5da1ded519a3527091654a5cc7c5`
- `819.46f14f5bd159e26a7397.js.LICENSE.txt`: `45f66c349eb99046f368fd455c7823e4e588f47ca18338c95bec8aba27704134`
- `819.46f14f5bd159e26a7397.js.map`: `241772c8b38fba77521141c60f642c869abdef8aee6a9f5d3920783edaa3f395`
- `index.html`: `e4ea06219cb5bc6f7626c54721c96f36d76587bb0df8e5088cee0f4027837562`
- `licenses/Pretendard-LICENSE.txt`: `d31ddd9f2bed32fd7e302a205cf2380ba0de6529152d239ef99cfb6f261bfc04`
- `main.2fe35c8e4efeec85b029.js`: `d8db7f2d5f80170b47de0aa58e3d283c5f930ffa1b8b535ce9c3c9259d054f57`
- `main.2fe35c8e4efeec85b029.js.map`: `028c26081db437007a32070d4d2a19991de3b282dbd282f15a78f643b600fde5`
- `main.css`: `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6`
- `main.css.map`: `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a`
- `service-worker.js`: `df6a55d8bfeb8aa5e4304ce9fe5bcde825013e86a41dc488c618defa1c335ba6`
- `workbox-39fa566e.js`: `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c`

---

## 이전 설치 기록

### 이전 대시보드 빌드

검증일: 2026-10-26. Source repository: `meta-gang/RAG-APP-UI`.
Source branch: `codex/ragang-ui-2026-modernization`.
Exact source SHA: `35e2829850a775fd60da183f2b66ba084dbe5563`.

Node 26.10.0 / npm 11.19.0에서 UI 테스트 38개와 타입 검사를 통과했다.
변경하지 않은 lockfile의 의존성은 앞선 설치에서 npm ci로 준비했다.
source commit 후 연속 두 production build의 전체 16개 파일
SHA-256 목록이 일치했다. 전체 파일 집합을 ragang/web/에 설치하고
MANIFEST.in을 같은 목록으로 갱신했다. 오래된 생성 자산은 작업영역 밖에 보관한 뒤 교체했다.

기본 화면은 짧은 표시 이름을 사용하고 기술 정보에 원본을 보존한다. 계산용 metric key는
전체 canonical evaluator 정보를 사용한다. 평가 입력 실행 ID와 실제 문서의 연결도 유지한다.

Index와 service worker는 같은 빌드 파일만 참조한다. HTML과 동적 ragang-session.js는
precache하지 않으며 navigation과 session bootstrap은 NetworkOnly다. 세션 bootstrap은
로컬 HTTP 서버가 실행별로 제공하므로 build artifact나 Git에 토큰을 넣지 않는다.
이전 service worker가 있던 브라우저는 새 빌드 활성화 후 한 번 새로고침이 필요할 수 있다.

## 설치 파일 SHA-256

- `12c5f3f90455943689153262702765ca.woff2`: `85ade9c84e0fc0bb6d920ea1e3c9231590200ba0a79264968c6b9a0fb527a2fc`
- `2ac864a194a4c2b8049b22eec5d89072.woff2`: `e03745300b3a5fbc59afe513946e38083628edf0954dbd025f37dfb08f54c618`
- `43b5c29006f365a91ccd1e8e9e0d04ee.woff2`: `302cb692a03de6e625f7272e5adfe8c75d3069eba320256c9d93572d505a88b9`
- `908.24eb09d4117c06a5b1b1.js`: `3d9819ad36d1ccd91058fcd12e48a3ad7b217889c0ed8b401eeb22eb8b015530`
- `908.24eb09d4117c06a5b1b1.js.LICENSE.txt`: `d0fe364d118744fae25dfc40064f78ec6ea8bc131f8fbd3d6ba5e3163b2fedb2`
- `908.24eb09d4117c06a5b1b1.js.map`: `d0391b2ef24c6c220922b3245492e28c27fdf52db11191dd65d3e7cfb7872414`
- `9a72164420c5bea92570652a34fd378f.woff2`: `cfaf5fe58b1fa5768f7ec867edd5a35bc8fbd8a5988ef9440df8ddbbb554d381`
- `a2b8ed27e25e7116ab30cab19b2fff77.woff2`: `06939e852b59474a2134e644c56e8bd2bd10f2d3997ec4afb2301e8b977b61b2`
- `d3283d226f8f74e7a8d573c221c95608.woff2`: `aacccc8381dde9f0aa6379831fc972b6e7fbebb8529a7adf6fe4e90e9840fe49`
- `index.html`: `05cabacb3af45f817bc2c3047f32e960b74845d15369260de01a7c2d51e19b91`
- `main.cf63212afe2a164df9e8.js`: `886e386cc89dbb1826dc2af59abba53f217988d71e0fcbc56e88a3db61a36528`
- `main.cf63212afe2a164df9e8.js.map`: `368146c972e21d9304adc3d690395f13d920588b351312e53bafde59b627a0f7`
- `main.css`: `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6`
- `main.css.map`: `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a`
- `service-worker.js`: `202522a17d1b6d15184bc8124ec766a9fad455be792a9c1d806da27abf5db353`
- `workbox-39fa566e.js`: `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c`

---

## 이전 설치 기록

### 이전 대시보드 빌드

검증일: 2026-10-25. Source repository: `meta-gang/RAG-APP-UI`.
Source branch: `codex/ragang-ui-2026-modernization`.
Exact source SHA: `506259325969336b411198ff48415c1683027b51`.

Node 26.10.0 / npm 11.19.0에서 npm ci, UI 테스트 24개, 타입 검사와 production build를 검증했다.
연속 두 build의 전체 16개 파일 SHA-256 목록이 일치했고, source commit 후 세 번째 build도 동일했다.
전체 파일 집합을 ragang/web/에 설치하고 MANIFEST.in을 같은 목록으로 갱신했다.

Index와 service worker는 같은 빌드 파일만 참조한다. HTML과 동적 ragang-session.js는 precache하지
않으며 navigation과 session bootstrap은 NetworkOnly다. 세션 bootstrap은 로컬 HTTP 서버가
실행별로 제공하므로 build artifact나 Git에 토큰을 넣지 않는다.

이전 버전의 service worker가 이미 열려 있던 브라우저는 새 빌드 활성화 후 한 번 새로고침해야 할 수
있다. 이후 navigation/세션 스크립트는 현재 서버에서 가져온다.

## 설치 파일 SHA-256

- `12c5f3f90455943689153262702765ca.woff2`: `85ade9c84e0fc0bb6d920ea1e3c9231590200ba0a79264968c6b9a0fb527a2fc`
- `2ac864a194a4c2b8049b22eec5d89072.woff2`: `e03745300b3a5fbc59afe513946e38083628edf0954dbd025f37dfb08f54c618`
- `304.a93eeb0835a69d3ec799.js`: `a7413ee7522c78caab77b6bdab6500dd445f0cb27630c7c9330a6049dd294401`
- `304.a93eeb0835a69d3ec799.js.LICENSE.txt`: `d0fe364d118744fae25dfc40064f78ec6ea8bc131f8fbd3d6ba5e3163b2fedb2`
- `304.a93eeb0835a69d3ec799.js.map`: `53f6b7abf87e7a14e1a0ed5c04097d6dc092286927e247bc643b35a90a16e181`
- `43b5c29006f365a91ccd1e8e9e0d04ee.woff2`: `302cb692a03de6e625f7272e5adfe8c75d3069eba320256c9d93572d505a88b9`
- `9a72164420c5bea92570652a34fd378f.woff2`: `cfaf5fe58b1fa5768f7ec867edd5a35bc8fbd8a5988ef9440df8ddbbb554d381`
- `a2b8ed27e25e7116ab30cab19b2fff77.woff2`: `06939e852b59474a2134e644c56e8bd2bd10f2d3997ec4afb2301e8b977b61b2`
- `d3283d226f8f74e7a8d573c221c95608.woff2`: `aacccc8381dde9f0aa6379831fc972b6e7fbebb8529a7adf6fe4e90e9840fe49`
- `index.html`: `07a355c74f21a78cec00c084434a311baa515bf5db02fb4fe4cc133e71761233`
- `main.a0c0b10b85ec64da476b.js`: `28dadc79450b5f82a7cc933c9fb4bde6fae8cfecfa55be47508187c7a86c0587`
- `main.a0c0b10b85ec64da476b.js.map`: `58a7c391a0e738564ec23713aed36f592941cb361e6db84857d0ad4071a801a9`
- `main.css`: `c0378f689e6834a74fc60720a80fba0d8ff90ceea3220a67af880fd1b6c2a8e6`
- `main.css.map`: `6ec164b95531dc26b48c95f3a63cb86ee643a131a021e3b963e220cfc8ba313a`
- `service-worker.js`: `1acbbcfaab71086071c15cee7bbd064befa76d9fdfb6cacbfbb5166fc9e566bf`
- `workbox-39fa566e.js`: `4fc0e53b2aa52344aef1a9cd1935bb67122816a6cf52606ccfd1738d3eec9b1c`

---

## 이전 조사 기록

# 프런트엔드 provenance 분석

분석 기준일: 2026-08-20

## 결론

과거 `ragang/web/` 번들의 정확한 source commit은 증명할 수 없었지만, 현재 설치된
번들은 `RAG-APP-UI`의 전용 modernization branch에서 검증·commit한 source를 직접
build한 것이다. Exact commit과 asset hash는 아래에 기록한다. `ragang/web/`의
minified 파일은 직접 수정하지 않는다.

## 근거

### 백엔드 번들 이력

- 백엔드 `30658ee`는 2025-12-02 19:06:07+09:00에 프런트엔드 빌드 파일을
  교체했다.
- 추적된 `index.html`은 `142.cbe331e0143c713c2b3a.js`와
  `main.24f72c7eb5c45ebc6887.js`만 로드한다.
- 작업 트리에 있던 다른 해시의 JS 파일은 `index.html`이나 추적된 서비스
  워커가 참조하지 않는 orphan 산출물이다. 이 파일들은 기존 사용자 파일이므로
  분석 중 삭제하지 않았다.

### 프런트엔드 이력

- `RAG-APP-UI`의 `61c4f4f`는 2025-12-02 18:55:49+09:00에 생성되었다.
  백엔드 번들 교체보다 약 11분 앞선다.
- 이 커밋은 starter 모듈 제외와 E2E 평가 표시를 추가했다. 추적된 백엔드
  main 번들에도 해당 기능 문자열과 이후 UI 구조가 존재한다.
- `origin/feat/info-out`의 끝은 `4943f86`(2025-11-10)이다. 이후
  `feat/begin` 계보에서 mock 데이터 제거, WebSocket 계약 수정, 라우팅,
  Run Queries, 히스토리 변환, starter/E2E 처리 등 다수 변경이 추가되었다.
  `feat/info-out` 자체에는 제거되기 전 mock 데이터 경로가 남아 있으므로 현재
  번들의 직접 소스가 될 수 없다.

## 분석 당시 재현성 판정

현재 상태의 `npm run build`는 성공하지만 재현 가능한 빌드는 아니다.

- `package-lock.json`이 추적되지 않고 `.gitignore`가 이를 제외한다.
- `webpack.common.js`가 `process.env` 전체를 `DefinePlugin`에 전달한다.
- 같은 소스와 같은 `node_modules`에서 연속 실행한 production build의 vendor와
  main content hash 및 파일 크기가 달라졌다.
- 이 방식은 빌드 환경에 따른 결과 변동뿐 아니라 브라우저 번들에 불필요한 환경
  값이 포함될 위험을 만든다.

정확한 provenance를 복구하려면 먼저 전체 환경 주입을 제거하고, Node/npm
버전과 락파일을 추적하며, clean checkout에서 두 번 빌드한 결과가 동일함을
검증해야 한다.

## 이번 작업의 재현성 복구

- `DefinePlugin`은 이제 공개 설정 `REACT_APP_WS_URL` 하나만 주입한다.
- `package-lock.json`을 추적 대상으로 복구하고 test/typecheck 스크립트를
  추가했다.
- Workbox source map에 임시 디렉터리가 기록되지 않도록 production service
  worker source map을 비활성화했다.
- Node 26.7.0/npm 11.19.0의 동일 작업트리에서 production build를 연속 두 번
  실행했고 전체 `dist/` 파일 SHA-256 목록이 일치했다.
- 검증된 전체 `dist/`를 백엔드에 동기화했으며, `index.html`과 service worker가
  같은 최신 해시 자산만 참조하는 것을 확인했다.

## 설치된 검증 빌드

- source repository: `meta-gang/RAG-APP-UI`
- source branch: `codex/ragang-ui-2026-modernization`
- exact source commit:
  `cd8ace19c0e2a25eecb315d5d556682e9305e1cf`
- build runtime: Node 26.7.0, npm 11.19.0
- verification: `npm ci`, `npm test`, `npm run typecheck`, production build
  연속 2회와 전체 `dist/` SHA-256 일치
- installed entry assets:
  - `672.b1ce182a0d38187a8faa.js`
  - `main.999a67e469b0ae75a858.js`
  - `main.css`
  - `service-worker.js`
  - `workbox-86637ee2.js`

핵심 파일 SHA-256은 다음과 같다.

- `index.html`: `296ae46cb2dc6b4cb978064d04d3b8c9d2d212335c898f26a1696297427137db`
- `672.b1ce182a0d38187a8faa.js`: `10c9e18323ba6a3a8ab81355237b178c815f34e32df217de754aa46cd54facf9`
- `main.999a67e469b0ae75a858.js`: `5710b718eab9bbd8b31e1a5125190991222f8a391f21a52a4c97cb5e09d20426`
- `service-worker.js`: `e9d1ef9246f4efbc6f5780296b11be35164bae5b281615fda1f29d77b0a87f5b`

## 안전한 소스-번들 흐름

1. UI 소스 저장소에서 변경한다.
2. 타입 검사와 테스트를 실행한다.
3. 추적된 락파일로 clean install한다.
4. production build를 두 번 실행해 파일 해시가 동일한지 확인한다.
5. 백엔드 `ragang/web/`에는 검증된 한 빌드의 전체 파일 집합만 설치한다.
6. `index.html`과 서비스 워커가 같은 해시 파일만 참조하는지 검사한다.
