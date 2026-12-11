# 검색 임베딩의 경계값과 순위 동점 검증

KorQuAD 1.0 개발 세트의 고유 문단 961개로 문자 2~3그램 TF-IDF 벡터를 만들었다. scikit-learn의
`TfidfVectorizer`에서 어휘를 최대 1,024개로 제한했다. 같은 문단을 검색 결과와 정답에 각각 넣으면
0이 아닌 동일 벡터의 코사인은 1이므로 `PrecisionMetric(mode="embedding", threshold=1)`에서
961개 모두 일치해야 한다. 두 번째 조건에서는 각 문단을 입력 순서상 다음 문단과 비교했다.
[공식 데이터](https://github.com/korquad/korquad.github.io/blob/61d7d6682948375dd8f06ef27e788fd19982af38/dataset/KorQuAD_v1.0_dev.json) · [scikit-learn TF-IDF](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html)

| 비교 조건 | 비교 문단 쌍 | 기존 임계값에서 일치 | 수정 후 일치 |
|---|---:|---:|---:|
| 같은 문단 | 961 | 660 | 961 |
| 입력 순서상 다음 문단 | 961 | 0 | 0 |

기존 구현에서는 정규화한 벡터의 내적이 반올림되면서 자기 자신과 비교해도 1보다 작아졌다.
버전 2는 내적이 임계값 근처일 때 입력 부동소수점 값의 정수 비율을 이용해 경계를 판정한다.
정확히 직교하면 `NegativeRejectionRateMetric`의 `<= 0` 조건과 embedding Precision의
`>= 0` 조건을 모두 만족한다. 영벡터의 코사인은 정의되지 않으므로 평가 실패로 기록한다.
위 수치는 수학적 경계 검증 결과다. 실제 검색 품질을 판단하려면 사용자 질문과 관련 문서 주석이 필요하다.
[SciPy 코사인 거리 정의](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.distance.cosine.html)

유클리드 거리·맨해튼 거리·GECE는 64차원 벡터, 검색 문서 10건, 서로 다른 크기 범위의 100개
배치에서 SciPy `cdist`의 문서별 거리 평균과 대조했다. 벡터의 크기 배율은
`10**Uniform(-140, 140)`으로 뽑았다(NumPy 시드 1865). 최대 상대 오차는 유클리드 거리와 GECE
`4.8e-16`, 맨해튼 거리 `4.1e-16`였다. [SciPy 거리 함수](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.distance.cdist.html)

중복 문서 세 건이 모두 정답과 일치하면 검색 결과 세 건 중 세 건을 맞힌 것이므로 Precision은 1이다.
답을 뒷받침하는 서로 다른 문서가 몇 개인지 판단할 때는 `scope.documents_total`과
`scope.unique_retrieved_texts`도 확인한다. 후자는 문자열이 정확히 다른 검색 결과의 수다.
같은 내용을 다르게 표현하거나 같은 문서를 다르게 잘라 얻은 텍스트는 각각 집계된다.

문서 간 다양성(`DiversityMetric`)과 유사도 분산(`PairwiseCosineSimilarityVariance`)은 버전 2에서
정규화한 벡터 사이의 제곱 거리를 이용한다. 같은 벡터만 있으면 다양성은 정확히 0이다. 문서가
두 건이면 서로 다른 쌍이 하나이므로 분산은 정확히 0이다. 두 벡터가 거의 나란해도 측정 가능한
작은 차이가 보존된다.

`RankingConsistencyKendallTau` 버전 2는 같은 항목 순서에 정렬된 두 정수 순위 벡터를 입력받는다.
각 벡터에서 값의 대소와 동점을 보존하는 작은 정수로 바꾼 뒤 SciPy의 Kendall τ-b를 계산한다.
기존 계산에서는 `[-1, 2**63 + 1, 2**63 + 2]`가 실수로 변환되며 다른 두 순위가 동점으로
합쳐졌다. `[1, 2, 3]`과 비교한 결과가 0.8165에서 정확한 1로 바뀌었다. 한쪽 순위가 모두 같으면
미평가로 기록한다. 순위별 문서 ID 목록을 가지고 있다면 공통된 문서 순서에 맞춰 순위로 변환한다.
[SciPy Kendall τ-b](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kendalltau.html)

재현한 환경은 NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.9.1이다. 아래 명령은 KorQuAD 원본의
SHA-256을 검사하고 두 조건을 재실행한다. 기존 부동소수점 계산의 반올림은 수치 라이브러리 및
플랫폼에 따라 달라질 수 있다.

```bash
python -m tests.integration.retrieval_geometry_corpus KorQuAD_v1.0_dev.json
python -m unittest tests.test_retrieval_geometry
```
