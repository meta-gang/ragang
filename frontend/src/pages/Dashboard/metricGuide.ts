import type { MetricScore } from '../../globals/types';
import { type Copy, inEveryLanguage } from '../../i18n';

type Guide = { name: Copy; summary: Copy; direction?: 'higher' | 'lower' };
/** `{0}` in a name is filled with `values`, so every language table can hold the same template. */
const guide = (
  en: string,
  ko: string,
  descEn: string,
  descKo: string,
  direction?: 'higher' | 'lower',
  ...values: unknown[]
): Guide => ({
  name: inEveryLanguage(ko, en, ...values),
  summary: inEveryLanguage(descKo, descEn),
  direction,
});
const guides: Record<string, Guide> = {
  KeywordMatchingMetric: guide(
    'Matching words',
    '겹치는 단어',
    'Counts words shared with the question. A useful document can use different words.',
    '질문과 겹치는 단어를 셉니다. 같은 뜻이라도 다른 단어를 쓰면 낮게 나옵니다.',
    'higher',
  ),
  JaccardSimilarityMetric: guide(
    'Word overlap',
    '단어 겹침 비율',
    'Divides shared words by all distinct words. Different wording can give a valid zero.',
    '공통 단어를 전체 고유 단어로 나눕니다. 표현이 다르면 0이 나올 수 있습니다.',
    'higher',
  ),
  CosineSimilarityMetric: guide(
    'Average document similarity',
    '문서 평균 유사도',
    'Averages the similarity of every returned document. One strong match can be diluted by unrelated results.',
    '반환된 모든 문서의 유사도를 평균냅니다. 좋은 문서가 하나 있어도 관계없는 문서가 많으면 낮아집니다.',
    'higher',
  ),
  EuclideanDistanceMetric: guide(
    'Straight-line distance',
    '직선 거리',
    'Measures the average distance from the question vector to the documents. Compare within the same model.',
    '질문 벡터와 문서 벡터 사이의 평균 직선 거리입니다. 같은 모델에서 비교하세요.',
    'lower',
  ),
  ManhattanDistanceMetric: guide(
    'Total distance across dimensions',
    '차원별 거리 합',
    'Adds the absolute difference along each vector dimension. The scale depends on the model.',
    '벡터의 차원별 차이를 더합니다. 값의 범위는 모델에 따라 달라집니다.',
    'lower',
  ),
  NegativeRejectionRateMetric: guide(
    'Rate of low-similarity documents',
    '유사도가 낮은 문서 비율',
    'Counts documents whose cosine similarity is zero or lower.',
    '코사인 유사도가 0 이하인 문서의 비율입니다.',
    'lower',
  ),
  PrecisionMetric: guide(
    'Reference match rate',
    '기준 문서 일치율',
    'Counts returned documents that meet the match threshold against reference documents.',
    '반환 문서 중 기준 문서와 설정한 유사도 이상으로 일치한 비율입니다.',
    'higher',
  ),
  RankingConsistencyKendallTau: guide(
    'Ranking agreement',
    '문서 순위 일치도',
    'Checks whether two rankings put the same items in the same relative order.',
    '두 순위가 같은 항목을 비슷한 순서에 두었는지 봅니다.',
    'higher',
  ),
  DiversityMetric: guide(
    'Document variety',
    '문서 다양성',
    'Compares returned documents with one another to see how different they are.',
    '반환 문서끼리 비교해 내용이 얼마나 다양한지 봅니다.',
  ),
  GeneralizedEmbeddingCoverageError: guide(
    'Average distance to the question',
    '질문과의 평균 거리',
    'Averages the vector distance from the question to every returned document. It depends on the embedding model.',
    '질문과 검색 문서 사이의 벡터 거리를 평균냅니다. 값은 임베딩 모델에 따라 달라집니다.',
    'lower',
  ),
  EmbeddingCosineSimilarityEvaluation: guide(
    'Best and average document match',
    '최고 및 평균 문서 유사도',
    'Combines the best document match with the average match across returned documents.',
    '가장 비슷한 문서의 점수와 전체 문서의 평균을 함께 반영합니다.',
    'higher',
  ),
  PairwiseCosineSimilarityVariance: guide(
    'Spread of document similarities',
    '문서 유사도의 편차',
    'Shows how much the similarities between pairs of documents vary.',
    '문서 쌍의 유사도가 얼마나 들쭉날쭉한지 보여줍니다.',
  ),
  RandomDocumentInjectionEffect: guide(
    'Effect of a distractor',
    '방해 문서의 영향',
    'Measures how much reference-match precision changes after adding a generated document.',
    '생성한 방해 문서를 더했을 때 기준 문서 일치율이 얼마나 바뀌는지 봅니다.',
    'lower',
  ),
  AnswerContextSimilarity: guide(
    'Answer and source similarity',
    '답변과 근거의 유사도',
    'Uses absolute cosine similarity. A high score alone cannot verify that the sources support the answer.',
    '코사인 유사도의 절댓값을 씁니다. 점수가 높아도 문서가 답변을 뒷받침하는지는 따로 확인해야 합니다.',
  ),
  AnswerCentricSimilarityVariance: guide(
    'Consistency across sources',
    '근거 문서 간 일관성',
    'Shows whether the answer has a similar relationship to the different source chunks.',
    '답변이 여러 근거 조각과 비슷한 관계를 갖는지 봅니다.',
    'higher',
  ),
  MutualInformation_KSG: guide(
    'Link between source and answer similarity',
    '근거와 답변 유사도의 관계',
    'Estimates how related two sets of similarity values are. Small source sets can give unstable estimates.',
    '두 유사도 값의 관계를 추정합니다. 검색 문서가 적으면 값이 불안정할 수 있습니다.',
  ),
  RetrievalDeviationfromAnswer: guide(
    'Source embedding spread',
    '근거 문서 벡터의 분산',
    'Shows how tightly the source vectors cluster. The answer cancels out of the calculation.',
    '근거 문서 벡터가 얼마나 모여 있는지 봅니다. 계산에서 답변 벡터는 소거됩니다.',
  ),
  RetrievaltopkMeanAnswerSimilarity: guide(
    'Answer similarity to the best sources',
    '상위 근거와 답변의 유사도',
    'Compares the answer with the best-matching subset and with all returned documents.',
    '가장 관련 있는 문서 묶음과 전체 문서 묶음에 대해 답변의 유사도를 비교합니다.',
  ),
  A2RYNFaithfulnessMetric: guide(
    'Claims supported by sources',
    '근거가 있는 주장',
    'A judge checks each claim against the returned documents.',
    '판정 모델이 각 주장을 검색 문서와 대조합니다.',
    'higher',
  ),
  A2RSimpleScoringFaithfulnessMetric: guide(
    'Strength of claim support',
    '주장을 뒷받침하는 정도',
    'A judge grades each claim by how well the sources support it.',
    '판정 모델이 근거가 각 주장을 얼마나 뒷받침하는지 채점합니다.',
    'higher',
  ),
  A2RHallucinationFaithfulnessMetric: guide(
    'Whole-answer support',
    '답변 전체의 근거',
    'A judge gives one verdict for the whole answer.',
    '판정 모델이 답변 전체에 하나의 판정을 내립니다.',
    'higher',
  ),
  A2RTruthfulFaithfulnessMetric: guide(
    'Claims without contradictions',
    '근거와 모순되지 않는 주장',
    'Checks for contradictions. A claim can pass without direct support.',
    '문서와 모순되는지 봅니다. 직접 뒷받침하는 근거가 없어도 통과할 수 있습니다.',
    'higher',
  ),
  A2RYNFaithfulnessMetricSingleCall: guide(
    'Claims supported by sources',
    '근거가 있는 주장',
    'A judge checks the answer and selected sources together. Review the input limits.',
    '판정 모델이 답변과 선택된 근거를 함께 봅니다. 실제 평가한 범위를 확인하세요.',
    'higher',
  ),
  A2RHybridFaithfulnessMetric: guide(
    'Claims supported by sources',
    '근거가 있는 주장',
    'Extracts claims first and checks them against the selected sources in batches.',
    '주장을 먼저 뽑고 선택한 근거와 묶어서 대조합니다.',
    'higher',
  ),
  AnswerQuerySimilarity: guide(
    'Answer and question similarity',
    '답변과 질문의 유사도',
    'Checks how close the answer is to the question in the embedding model. This can be high for a wrong answer.',
    '임베딩 모델에서 답변과 질문이 얼마나 가까운지 봅니다. 틀린 답변도 높게 나올 수 있습니다.',
    'higher',
  ),
  e2eCosineConsistencyMetric: guide(
    'Agreement across answers',
    '여러 답변의 일치도',
    'Compares multiple answers to the same question.',
    '같은 질문에 대한 여러 답변을 서로 비교합니다.',
    'higher',
  ),
  e2eCovarianceConsistencyMetric: guide(
    'Variation across answers',
    '여러 답변의 편차',
    'Measures how much each answer’s similarity to the question varies.',
    '질문과 각 답변의 유사도가 얼마나 달라지는지 봅니다.',
    'lower',
  ),
  E2ESYNRelevancyMetric: guide(
    'Answer relevance',
    '질문에 맞는 답변',
    'A judge decides whether the answer addresses the question.',
    '판정 모델이 답변이 질문에 맞는지 판단합니다.',
    'higher',
  ),
  E2EScoringRelevancyMetric: guide(
    'Degree of answer relevance',
    '답변이 질문에 맞는 정도',
    'A judge grades how closely the answer addresses the question.',
    '판정 모델이 답변이 질문에 얼마나 맞는지 채점합니다.',
    'higher',
  ),
  E2EQGenRelevancyMetric: guide(
    'Questions implied by the answer',
    '답변에서 예상되는 질문',
    'Generates questions from the answer and compares them with the original question.',
    '답변에서 예상 질문을 만들고 원래 질문과 비교합니다.',
    'higher',
  ),
};

/**
 * Finds the plain-language explanation of a built-in metric.
 *
 * @param metric Metric result with its recorded evaluator.
 * @returns The explanation, or undefined for custom and unknown metrics.
 */
export function metricGuide(metric: MetricScore) {
  const implementation: unknown = metric.evaluator?.implementation;
  const name = typeof implementation === 'string' ? implementation.split('.').at(-1) : undefined;
  if (name === 'RankedRetrievalMetric') {
    const settings = metric.evaluator?.settings;
    const k = settings?.k;
    if (!Number.isInteger(k) || k < 1) return undefined;
    if (settings.measure === 'Recall')
      return guide(
        'Relevant documents found in the top {0}',
        '상위 {0}개에서 찾은 기준 문서 비율',
        'Counts the share of all marked relevant documents that appeared within the cutoff.',
        '관련 있다고 표시한 문서 가운데 상위 검색 결과에 포함된 비율입니다.',
        'higher',
        k,
      );
    if (settings.measure === 'RR')
      return guide(
        'First relevant result in the top {0}',
        '상위 {0}개에서 첫 기준 문서 순위',
        'The first relevant result scores 1 at rank one, 0.5 at rank two, and zero if absent from the cutoff.',
        '첫 관련 문서가 1위면 1점, 2위면 0.5점입니다. 상위 결과에 없으면 0점입니다.',
        'higher',
        k,
      );
    if (settings.measure === 'nDCG')
      return guide(
        'Ranking quality in the top {0}',
        '상위 {0}개 문서의 순위 품질',
        'Rewards putting documents with higher relevance grades earlier. The best possible ordering scores 1.',
        '관련성이 높다고 표시한 문서가 앞에 있을수록 점수가 올라갑니다. 가장 좋은 순서가 1점입니다.',
        'higher',
        k,
      );
  }
  if (name === 'SubquestionCoverageMetric') {
    const target = metric.evaluator?.settings?.target;
    if (target === 'answer')
      return guide(
        'Parts addressed by the answer',
        '답변이 다룬 항목',
        'Counts the parts the answer addressed. A wrong answer can address every part. Check the cited wording and correctness separately.',
        '답변에서 다룬 항목의 비율입니다. 틀린 내용도 질문에 답했다면 포함되므로, 인용한 문장과 정답 여부를 함께 확인하세요.',
        'higher',
      );
    if (target === 'documents')
      return guide(
        'Parts supported by retrieval',
        '검색 자료로 답할 수 있는 항목',
        'Shows which parts the judge could answer from the retrieved documents. Open the cited wording for each part.',
        '질문의 각 항목에 답할 근거를 검색 자료에서 찾았는지 보여줍니다. 판정 모델이 고른 원문을 항목별로 확인하세요.',
        'higher',
      );
  }
  return name && Object.hasOwn(guides, name) ? guides[name] : undefined;
}

/** Whether the metric is an experimental proxy that must not be read as a quality score. */
export function isExperimentalMetric(metric: MetricScore): boolean {
  if (
    ['experimental_similarity_proxy', 'experimental_source_dispersion'].includes(
      metric.evaluator?.settings?.evaluation_kind,
    )
  )
    return true;
  const impl = metric.evaluator?.implementation;
  if (typeof impl === 'string')
    return ['AnswerContextSimilarity', 'RetrievalDeviationfromAnswer'].some(
      (name) => impl === `ragang.metrics.builtin.generator.non_llm_based.${name}`,
    );
  return ['ACS', 'RDA'].includes(metric.name);
}
