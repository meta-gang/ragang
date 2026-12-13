import { t } from '../../i18n';
import React from 'react';
import { Link } from 'react-router-dom';
import { MessageSquare, Files } from 'lucide-react';
import * as S from './Dashboard.styled';
import { historyOnly } from '../../utils/dashboardMode';

/** Shown when there are no evaluation runs. Separates "still loading" from "nothing saved". */
export function DashboardEmptyState({ loaded }: { loaded: boolean }) {
  if (historyOnly && loaded)
    return (
      <S.ChartBox>
        <S.BoxTitleH3>{t('서비스 요청을 기다리는 중')}</S.BoxTitleH3>
        <S.QueryInfoText>
          {t('ragang observe가 이 흐름에 첫 평가를 저장하면 결과가 자동으로 표시됩니다.')}
        </S.QueryInfoText>
      </S.ChartBox>
    );
  return (
    <S.ChartBox>
      <S.BoxTitleH3>{loaded ? t('첫 평가 실행을 시작하세요') : t('실행 이력을 불러오고 있습니다')}</S.BoxTitleH3>
      <S.QueryInfoText>
        {loaded
          ? t(
              '저장된 실행이 없습니다. 실시간 검증에서 질문 하나를 실행하거나, 질문 파일로 여러 질문을 한 번에 평가하세요.',
            )
          : t('로컬 서버가 실행 중인지 확인하세요. 연결을 다시 시도하려면 위의 새로고침을 누르세요.')}
      </S.QueryInfoText>
      <S.EmptyActions>
        <S.TextButton as={Link} to="/test">
          <MessageSquare size={15} />
          {t('실시간 검증 열기')}
        </S.TextButton>
        <S.TextButton as={Link} to="/run-queries">
          <Files size={15} />
          {t('질문 파일 평가')}
        </S.TextButton>
      </S.EmptyActions>
    </S.ChartBox>
  );
}
