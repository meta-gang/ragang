# 국내 기업의 공개 한국어 문서로 만든 판정 검증 사례

2026년 12월 11일 기준, 국내 서비스의 공식 발행처 12곳에서 한국어 안내 18개를 확인했다. 결제 요청과 승인, 가상계좌 환불 특약, API 유효기간, 신분증 OCR 지원 버전, 친구 목록 조회, 메시지 수신 등 담당자가 근거를 대조할 수 있는 질문 27개를 구성했다. 문서 원문은 발행처에서 열 수 있고, 사례 파일에는 사실을 새로 서술한 짧은 문단과 근거 위치가 있다. 카카오와 카카오엔터프라이즈처럼 같은 기업집단의 발행처가 포함되어 있어 발행처의 수는 서로 독립적인 기업집단 수와 다를 수 있다. [사례·파일별 출처·자료 시점](../../examples/korean_judge/company_sources.json)

## 더 찾아볼 수 있는 공식 문서

제목과 고정 원문 주소를 담은 TSV 목록에는 발행처 13곳의 자료 346개가 있다. 포트원 304개, 채널톡 27개, 그 밖의 발행처 11곳의 자료 15개로 결제 개발 문서의 비중이 높다. 운영자 질문 27개에는 이 중 18개를 사용했다. TSV는 스프레드시트에서 열고 발행처와 제목으로 검색할 수 있다. [한국어 공식 문서 목록 (TSV)](company-korean-source-index.tsv)

수집 범위는 세 저장소의 고정 판본에서 제품 문서 후보 501개를 열어 본문에 한글 음절이 12자 이상 있는 파일(332개)을 골라낸 뒤, 사례별 출처와 합쳐 같은 주소를 한 번씩 남긴 것이다. 범위는 포트원 개발자센터의 한국어 가이드와 릴리스 노트, 채널톡 앱 SDK의 한국어 가이드, 네이버클라우드 Terraform 문서 폴더였다. 네이버클라우드 폴더는 이 언어 조건을 만족한 파일이 하나였다. 한글 문자 수는 후보를 찾는 기준이므로 제목이 영어이거나 본문이 한·영 혼용일 수 있다. [포트원 판본](https://github.com/portone-io/developers.portone.io/tree/6a068fa53d6eb63f2acdd0bab815218f2068e3d4/src/routes) · [채널톡 판본](https://github.com/channel-io/app-sdk/tree/8af1d28b05b0418083526b54eca3574b464ca9d0/docs/guides/ko) · [네이버클라우드 판본](https://github.com/NaverCloudPlatform/terraform-ncloud-docs/tree/feb30252f4158b14926ae90db916e1fffa481475/docs)

## 출처와 질문

| 공식 발행처 | 질문 수 | 확인한 원문 |
| --- | ---: | --- |
| 토스페이먼츠 | 2 | [결제위젯 JSP 샘플](https://github.com/tosspayments/tosspayments-sample/blob/d3011d48e736ec2be3d80f36dedbcc79a72c21b8/jsp-javascript/public/widget/README.md#L33-L35) |
| 포트원 | 3 | [V2 웹훅 재전송 정책](https://github.com/portone-io/developers.portone.io/blob/6a068fa53d6eb63f2acdd0bab815218f2068e3d4/src/routes/%28root%29/opi/ko/integration/webhook/readme-v2.mdx#L489-L493) · [V2 취소 및 가상계좌 환불](https://github.com/portone-io/developers.portone.io/blob/6a068fa53d6eb63f2acdd0bab815218f2068e3d4/src/routes/%28root%29/opi/ko/integration/cancel/v2/readme.mdx#L173-L175) |
| 부트페이 | 3 | [Python 백엔드 SDK 결제·토큰](https://github.com/bootpay/backend-python/blob/c32873db6108ed62a82df62ebe1703401d301798/README.md#L90-L92) |
| 채널톡 | 4 | [앱 SDK Polling 확장](https://github.com/channel-io/app-sdk/blob/8af1d28b05b0418083526b54eca3574b464ca9d0/docs/guides/ko/extensions/polling.md#L15-L18) · [OAuth 확장](https://github.com/channel-io/app-sdk/blob/8af1d28b05b0418083526b54eca3574b464ca9d0/docs/guides/ko/extensions/oauth.md#L8-L14) |
| NHN Cloud | 2 | [신용카드 OCR 결과 표시](https://github.com/nhn/nhncloud.android.sdk/blob/ac4913e26828094758fe2be68b3e3be25268989b/OCR/CreditCardRecognizer/docs/secure_text_view.md#L1-L8) · [신분증 진위 확인 수동 입력](https://github.com/nhn/nhncloud.android.sdk/blob/ac4913e26828094758fe2be68b3e3be25268989b/OCR/IdCardRecognizer/docs/authenticity_user_input_guide.md#L13-L14) |
| 네이버 | 2 | [안드로이드 네이버 아이디로 로그인 SDK](https://github.com/naver/naveridlogin-sdk-android/blob/5f777560b46e9c3d344e07a54fb491849da31adb/README.md#L45-L47) · [안드로이드 로그인 SDK 4.2.3 변경사항](https://github.com/naver/naveridlogin-sdk-android/blob/5f777560b46e9c3d344e07a54fb491849da31adb/CHANGELOG.md#L8-L14) |
| 카카오 | 2 | [카카오톡 친구 목록 조회 Flutter API 설명](https://github.com/kakao/kakao_flutter_sdk/blob/abae860c633d7264b7731538ffb8fe2c1c774acb/packages/kakao_flutter_sdk_talk/lib/src/talk_api.dart#L131-L136) · [동의항목 추가 동의 Flutter API 설명](https://github.com/kakao/kakao_flutter_sdk/blob/abae860c633d7264b7731538ffb8fe2c1c774acb/packages/kakao_flutter_sdk_user/lib/src/user_api.dart#L210-L214) |
| 카카오엔터프라이즈 | 1 | [카카오클라우드 튜토리얼 보관 예제](https://github.com/kakaoenterprise/kakaocloud-tutorials/blob/3eac97c0b31289853a8eacc856dba47704224fdd/README.md#L17-L26) |
| SOLAPI | 2 | [Python MMS 전송 예제](https://github.com/solapi/solapi-python/blob/bd3c6c9645942e3fe2cff46da1125fde38a80bbc/examples/simple/send_mms.py#L12-L31) · [Django 웹훅 수신 예제](https://github.com/solapi/solapi-python/blob/bd3c6c9645942e3fe2cff46da1125fde38a80bbc/examples/webhook/django_example/README.md#L14-L20) |
| 엘그라운드 | 2 | [루트 사이버몰 회원 이용약관 제22조 제4항 및 제23조 제4항](https://github.com/el-ground/roout-policies/blob/6fc797eea1f6c56e1d1128cbaae3b66b50a6e823/terms-and-conditions.md#L174-L180) |
| 넷폼 | 2 | [단지온 개인정보 처리방침 제3조 개인정보의 보유 및 이용 기간 (2026년 10월 22일 수정본)](https://github.com/netformrnd-lab/danjion-policy/blob/3adc12ef582a2a2f263470f796aefca66844ca55/privacy.html#L210-L213) |
| 래스피 | 2 | [Match 이용약관 제6조 및 개인정보처리방침 제4항 (2025년 7월 25일 적용본)](https://github.com/raspy-team/match-policy/blob/1e4a173e8790f902ed1ee4bdc92f98a90e5cbf99/README.md#L36-L39) |

GitHub 원문은 커밋 SHA와 줄 번호로 고정했다. 자료 시점은 열람한 판본의 커밋 날짜다. 과거 버전이나 특정 SDK에 한정된 안내는 질문에 그 범위를 넣었다. 예를 들어 네이버의 배포 형식 변경은 Android 로그인 SDK **4.2.3**에 관한 질문이다. SDK 예제의 동작과 특정 제품 문서를 회사 전체의 현재 약관으로 확대하면 안 된다. 저장소에 라이선스가 표시되지 않은 경우 사례 목록에는 `null`로 남겼다.

소비자 약관 세 곳에는 광고와 다른 상품의 반송비, 교환 재고가 없는 경우, 하자 사진과 SMS 인증번호의 보유기간 기산점, 게시물의 저작권, 정보의 처리 국가에 관한 질문을 넣었다. 루트 자료는 2021년 보관본, 단지온은 2026년 10월 수정본, Match는 2025년 7월 적용본이다. 현재 고객의 권리나 계약 조건을 안내할 때는 적용 시점의 약관을 다시 확인해야 한다.

## 한 질문에 다섯 번 판정하는 이유

같은 질문에 대해 다음 다섯 기록을 생성한다.

| 제공한 자료 | 답변 | 기대하는 해석 |
| --- | --- | --- |
| 답이 적힌 문단 | 정답 | 문서로 답할 수 있고 실제 답도 맞음 |
| 답이 적힌 문단 | 숫자·단위·대상·예외 등을 바꾼 오답 | 답할 수 있었지만 답변의 사실이 틀림 |
| 답이 적힌 문단 | 보류 | 답할 수 있는데 답을 주지 않음 |
| 질문의 답을 뺀 다른 문단 | 같은 오답 | 자료도 부족하고 답도 틀림 |
| 질문의 답을 뺀 다른 문단 | 보류 | 제공한 자료만으로 답을 확인할 수 없어 보류가 적절함 |

예를 들어 부트페이 토큰의 유효기간은 30**분**이다. 같은 숫자를 가진 30**초**를 오답으로 넣었다. 채널톡의 Polling 제한 시간은 반대로 기본 30**초**를 30**분**으로 바꾸었다. 포트원 문서에서는 가상계좌 환불에 필요한 특약의 예외를 빠뜨린 답변을 시험한다. 토스페이먼츠 사례는 결제 요청의 결과를 받았더라도 별도 승인 단계가 남아 있다는 운영상 차이를 묻는다. 이들 근거는 위 원문 표에서 확인할 수 있다.

27개의 질문이 54개의 질문·자료 조합과 135개의 판정 입력이 된다. 같은 질문·자료에서 파생한 답변은 동일한 `group_id`를 쓰며, 문서를 바꾼 조건에서도 원래 질문을 `case_id`로 찾을 수 있다. 금융·개발 지원 질문을 고르게 넣기 위해 직접 고른 사례로, 실제 고객 문의 묶음이나 독립 전문가가 라벨링한 표본은 아니다. 독립적인 표본 수를 135로 두거나 운영 실패율을 추정하는 데 쓰면 안 된다.

## 정답과 오답 중 문서와 단어가 더 비슷한 쪽

같은 문서와 정답·오답의 Jaccard 점수를 각각 계산했다. 같은 문서에서 정답이 더 높아야 하는 예시 27쌍에서 결과는 다음과 같다. 임계값을 적용하지 않았고, 이 표는 언어 모델 판정 정확도를 측정하지 않는다.

| 단어 분석기 | 정답 점수가 높음 | 동점 | 오답 점수가 높음 | 미측정 |
| --- | ---: | ---: | ---: | ---: |
| 공백 | 18 | 7 | 2 | 0 |
| 정규식 | 20 | 3 | 4 | 0 |
| Kiwi 0.25.1 | 19 | 4 | 4 | 0 |

부트페이 사례에서 Kiwi로 얻은 두 점수는 15.38%로 같았다. 카카오 친구 목록에서 `limit`과 `offset` 중 하나를 고르는 질문도 두 단어가 모두 문서에 있어 9.09%로 동점이었다. 명시된 기한은 수치와 단위를 확인해야 하고, 예외나 인자의 역할은 주장을 원문과 대조해야 한다.

## 재현

저장소 루트에서 실행한다. 판정 입력을 생성하는 명령은 Python 표준 라이브러리만 사용한다. `--first-per-issuer`를 지정하면 파일에 적힌 순서대로 발행처마다 첫 질문의 5조건을 뽑아 총 60행이 된다. 마지막 단어 점수 비교 명령에는 RAGANG의 한국어 선택 의존성 `ragang[ko]`가 필요하다.

```bash
python examples/korean_judge/export_company_cases.py > company-cases.jsonl
python examples/korean_judge/export_company_cases.py --first-per-issuer > first-per-issuer.jsonl
python examples/korean_judge/compare_company_lexical.py > company-word-scores.json
```
