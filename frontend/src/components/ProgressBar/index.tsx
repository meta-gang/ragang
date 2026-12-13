import { t } from '../../i18n';
import React from 'react';
import * as S from './ProgressBar.styled';

/** Progress indicator. Without a known percentage it stays indeterminate instead of inventing one. */
export const ProgressBar: React.FC<{ progress?: number; message: string }> = ({ progress, message }) => {
  const value =
    typeof progress === 'number' && Number.isFinite(progress) ? Math.max(0, Math.min(100, progress)) : undefined;
  return (
    <S.ProgressBarContainer>
      <S.ProgressText>{t('작업을 진행하고 있습니다')}</S.ProgressText>
      <S.ProgressWrapper
        role="progressbar"
        aria-label={t('평가 진행률')}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={value === undefined ? undefined : Math.floor(value)}
        aria-valuetext={value === undefined ? t('준비 중') : `${Math.floor(value)}%`}
      >
        <S.ProgressIndicator $progress={value} />
      </S.ProgressWrapper>
      <S.ProgressMessage>
        {message}
        {value === undefined ? '' : ` · ${Math.floor(value)}%`}
      </S.ProgressMessage>
    </S.ProgressBarContainer>
  );
};
